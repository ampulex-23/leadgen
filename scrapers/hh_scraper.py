from typing import List, Optional
from datetime import datetime, timedelta
import httpx
import yaml
from pathlib import Path

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.core.database.models import LeadSource
from leadgen.core.utils.rate_limiter import rate_limiter
from .base import BaseScraper

log = get_logger(__name__)


class HHScraper(BaseScraper):
    """HeadHunter vacancy scraper using official API."""
    
    source = LeadSource.HH
    BASE_URL = 'https://api.hh.ru'
    
    def __init__(self):
        super().__init__()
        self.config = self._load_config()
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={
                'User-Agent': 'LeadGen/1.0 (contact@example.com)',
                'Accept': 'application/json',
            },
            timeout=30.0,
        )
    
    def _load_config(self) -> dict:
        """Load scraper config from sources.yaml."""
        config_path = Path(__file__).parent.parent / 'filters' / 'sources.yaml'
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                sources = yaml.safe_load(f)
                return sources.get('sources', {}).get('headhunter', {})
        return {}
    
    async def fetch_listings(self) -> List[dict]:
        """Fetch vacancies from HH API."""
        all_vacancies = []
        
        filters = self.config.get('filters', {})
        areas = filters.get('areas', [1, 2])  # Moscow, SPb by default
        keywords = filters.get('keywords', ['директор', 'руководитель'])
        professional_roles = filters.get('professional_roles', [26])
        
        # Search for each keyword in each area
        for area in areas:
            for keyword in keywords:
                vacancies = await self._search_vacancies(
                    text=keyword,
                    area=area,
                    professional_roles=professional_roles,
                )
                all_vacancies.extend(vacancies)
        
        # Deduplicate by vacancy ID
        seen_ids = set()
        unique_vacancies = []
        for v in all_vacancies:
            if v['id'] not in seen_ids:
                seen_ids.add(v['id'])
                unique_vacancies.append(v)
        
        return unique_vacancies
    
    async def _search_vacancies(
        self,
        text: str,
        area: int,
        professional_roles: List[int] = None,
        date_from: datetime = None,
    ) -> List[dict]:
        """Search vacancies with given parameters."""
        vacancies = []
        
        if date_from is None:
            date_from = datetime.now() - timedelta(days=1)
        
        params = {
            'text': text,
            'area': area,
            'date_from': date_from.strftime('%Y-%m-%d'),
            'per_page': 100,
            'page': 0,
            'order_by': 'publication_time',
        }
        
        if professional_roles:
            params['professional_role'] = professional_roles
        
        # Exclude keywords
        exclude_keywords = self.config.get('filters', {}).get('exclude_keywords', [])
        if exclude_keywords:
            exclude_text = ' '.join([f'NOT {kw}' for kw in exclude_keywords])
            params['text'] = f'{text} {exclude_text}'
        
        try:
            # Respect rate limits
            await rate_limiter.acquire('hh', settings.hh.rate_limit, 60)
            
            response = await self.client.get('/vacancies', params=params)
            response.raise_for_status()
            data = response.json()
            
            vacancies.extend(data.get('items', []))
            total_pages = data.get('pages', 1)
            
            # Fetch remaining pages (max 20 pages = 2000 results)
            for page in range(1, min(total_pages, 20)):
                await rate_limiter.acquire('hh', settings.hh.rate_limit, 60)
                
                params['page'] = page
                response = await self.client.get('/vacancies', params=params)
                response.raise_for_status()
                data = response.json()
                vacancies.extend(data.get('items', []))
            
            log.info('HH search completed', text=text, area=area, count=len(vacancies))
            
        except httpx.HTTPStatusError as e:
            log.error('HH API error', status=e.response.status_code, error=str(e))
        except Exception as e:
            log.error('HH search failed', error=str(e))
        
        return vacancies
    
    def parse_listing(self, raw: dict) -> dict:
        """Parse HH vacancy to lead data."""
        employer = raw.get('employer', {})
        area = raw.get('area', {})
        
        company_name = employer.get('name', '')
        
        # Skip if matches stopwords
        if self.should_skip({'company_name': company_name, 'description': raw.get('snippet', {}).get('responsibility', '')}):
            return None
        
        return {
            'source_id': str(raw.get('id')),
            'source_url': raw.get('alternate_url', ''),
            'company_name': company_name,
            'phone': None,  # HH doesn't expose phones in API
            'address': area.get('name', ''),
            'description': raw.get('name', ''),  # Vacancy title
        }
    
    async def get_employer_details(self, employer_id: str) -> Optional[dict]:
        """Get detailed employer information."""
        try:
            await rate_limiter.acquire('hh', settings.hh.rate_limit, 60)
            
            response = await self.client.get(f'/employers/{employer_id}')
            response.raise_for_status()
            return response.json()
        except Exception as e:
            log.error('Failed to get employer details', employer_id=employer_id, error=str(e))
            return None
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
