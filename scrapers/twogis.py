from typing import List, Optional
import httpx
import yaml
from pathlib import Path

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.core.database.models import LeadSource
from leadgen.core.utils.rate_limiter import rate_limiter
from .base import BaseScraper

log = get_logger(__name__)


class TwoGisScraper(BaseScraper):
    """2GIS organizations scraper using Catalog API."""
    
    source = LeadSource.TWOGIS
    BASE_URL = 'https://catalog.api.2gis.com/3.0'
    
    def __init__(self):
        super().__init__()
        self.config = self._load_config()
        self.api_key = settings.twogis_api_key if hasattr(settings, 'twogis_api_key') else None
        self.client = httpx.AsyncClient(timeout=30.0)
    
    def _load_config(self) -> dict:
        """Load scraper config from sources.yaml."""
        config_path = Path(__file__).parent.parent / 'filters' / 'sources.yaml'
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                sources = yaml.safe_load(f)
                return sources.get('sources', {}).get('twogis', {})
        return {}
    
    async def fetch_listings(self) -> List[dict]:
        """Fetch organizations from 2GIS."""
        all_orgs = []
        
        if not self.config.get('enabled', True):
            log.info('2GIS scraper disabled')
            return []
        
        if not self.api_key:
            log.warning('2GIS API key not configured')
            return []
        
        search_queries = self.config.get('search_queries', [])
        region_ids = self.config.get('region_ids', [32])  # Moscow by default
        
        for region_id in region_ids:
            for query in search_queries:
                orgs = await self._search_organizations(query, region_id)
                all_orgs.extend(orgs)
        
        # Deduplicate by organization ID
        seen_ids = set()
        unique_orgs = []
        for org in all_orgs:
            org_id = org.get('id')
            if org_id and org_id not in seen_ids:
                seen_ids.add(org_id)
                unique_orgs.append(org)
        
        return unique_orgs
    
    async def _search_organizations(self, query: str, region_id: int) -> List[dict]:
        """Search organizations by query in region."""
        organizations = []
        page = 1
        
        try:
            while True:
                await rate_limiter.acquire('twogis', 10, 60)  # 10 requests per minute
                
                params = {
                    'q': query,
                    'region_id': region_id,
                    'type': 'branch',
                    'page': page,
                    'page_size': 50,
                    'key': self.api_key,
                    'fields': 'items.contact_groups,items.address,items.name_ex',
                }
                
                response = await self.client.get(f'{self.BASE_URL}/items', params=params)
                response.raise_for_status()
                data = response.json()
                
                items = data.get('result', {}).get('items', [])
                if not items:
                    break
                
                organizations.extend(items)
                
                # Check if more pages
                total = data.get('result', {}).get('total', 0)
                if page * 50 >= total or page >= 20:  # Max 1000 results
                    break
                
                page += 1
            
            log.info('2GIS search completed', query=query, region_id=region_id, count=len(organizations))
            
        except httpx.HTTPStatusError as e:
            log.error('2GIS API error', status=e.response.status_code, error=str(e))
        except Exception as e:
            log.error('2GIS search failed', error=str(e))
        
        return organizations
    
    def parse_listing(self, raw: dict) -> dict:
        """Parse 2GIS organization to lead data."""
        org_id = raw.get('id')
        name = raw.get('name', '')
        
        # Get address
        address_info = raw.get('address', {})
        address = address_info.get('name', '')
        
        # Get phones from contact groups
        phone = None
        contact_groups = raw.get('contact_groups', [])
        for group in contact_groups:
            contacts = group.get('contacts', [])
            for contact in contacts:
                if contact.get('type') == 'phone':
                    phone = contact.get('value')
                    break
            if phone:
                break
        
        # Skip if matches stopwords
        if self.should_skip({'company_name': name}):
            return None
        
        return {
            'source_id': str(org_id),
            'source_url': f'https://2gis.ru/firm/{org_id}',
            'company_name': name,
            'phone': phone,
            'address': address,
            'description': raw.get('rubrics', [{}])[0].get('name', '') if raw.get('rubrics') else '',
        }
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
