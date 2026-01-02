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


class YandexMapsScraper(BaseScraper):
    """Yandex Maps organizations scraper using Geosearch API."""
    
    source = LeadSource.YANDEX_MAPS
    BASE_URL = 'https://search-maps.yandex.ru/v1/'
    
    def __init__(self):
        super().__init__()
        self.config = self._load_config()
        self.api_key = settings.yandex_maps_api_key if hasattr(settings, 'yandex_maps_api_key') else None
        self.client = httpx.AsyncClient(timeout=30.0)
    
    def _load_config(self) -> dict:
        """Load scraper config from sources.yaml."""
        config_path = Path(__file__).parent.parent / 'filters' / 'sources.yaml'
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                sources = yaml.safe_load(f)
                return sources.get('sources', {}).get('yandex_maps', {})
        return {}
    
    async def fetch_listings(self) -> List[dict]:
        """Fetch organizations from Yandex Maps."""
        all_orgs = []
        
        if not self.config.get('enabled', True):
            log.info('Yandex Maps scraper disabled')
            return []
        
        if not self.api_key:
            log.warning('Yandex Maps API key not configured')
            return []
        
        search_queries = self.config.get('search_queries', [])
        regions = self.config.get('regions', ['Москва'])
        
        for region in regions:
            for query in search_queries:
                orgs = await self._search_organizations(f'{query} {region}')
                all_orgs.extend(orgs)
        
        # Deduplicate by organization ID
        seen_ids = set()
        unique_orgs = []
        for org in all_orgs:
            org_id = org.get('properties', {}).get('CompanyMetaData', {}).get('id')
            if org_id and org_id not in seen_ids:
                seen_ids.add(org_id)
                unique_orgs.append(org)
        
        return unique_orgs
    
    async def _search_organizations(self, query: str) -> List[dict]:
        """Search organizations by query."""
        organizations = []
        
        try:
            await rate_limiter.acquire('yandex_maps', 10, 60)  # 10 requests per minute
            
            params = {
                'text': query,
                'type': 'biz',
                'lang': 'ru_RU',
                'results': 500,
                'apikey': self.api_key,
            }
            
            response = await self.client.get(self.BASE_URL, params=params)
            response.raise_for_status()
            data = response.json()
            
            features = data.get('features', [])
            organizations.extend(features)
            
            log.info('Yandex Maps search completed', query=query, count=len(features))
            
        except httpx.HTTPStatusError as e:
            log.error('Yandex Maps API error', status=e.response.status_code, error=str(e))
        except Exception as e:
            log.error('Yandex Maps search failed', error=str(e))
        
        return organizations
    
    def parse_listing(self, raw: dict) -> dict:
        """Parse Yandex Maps organization to lead data."""
        properties = raw.get('properties', {})
        company_meta = properties.get('CompanyMetaData', {})
        
        org_id = company_meta.get('id')
        name = company_meta.get('name', '')
        address = company_meta.get('address', '')
        
        # Get phones
        phones = company_meta.get('Phones', [])
        phone = phones[0].get('formatted') if phones else None
        
        # Get website
        url = company_meta.get('url', '')
        
        # Skip if matches stopwords
        if self.should_skip({'company_name': name}):
            return None
        
        return {
            'source_id': str(org_id),
            'source_url': url or f'https://yandex.ru/maps/org/{org_id}',
            'company_name': name,
            'phone': phone,
            'address': address,
            'description': company_meta.get('Categories', [{}])[0].get('name', ''),
        }
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
