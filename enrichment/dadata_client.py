from typing import Optional, List
import httpx

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.core.utils.rate_limiter import rate_limiter

log = get_logger(__name__)


class DaDataClient:
    """DaData API client for company data enrichment."""
    
    BASE_URL = 'https://suggestions.dadata.ru/suggestions/api/4_1/rs'
    
    def __init__(self):
        self.api_key = settings.dadata.api_key
        self.secret_key = settings.dadata.secret_key
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Authorization': f'Token {self.api_key}' if self.api_key else '',
            },
            timeout=30.0,
        )
    
    async def find_company(self, query: str, count: int = 5) -> List[dict]:
        """
        Find company by name, INN, or OGRN.
        
        Returns list of suggestions with company data.
        """
        if not self.api_key:
            log.warning('DaData API key not configured')
            return []
        
        try:
            await rate_limiter.acquire('dadata', 10, 1)  # 10 requests per second
            
            response = await self.client.post(
                '/findById/party',
                json={'query': query, 'count': count}
            )
            response.raise_for_status()
            data = response.json()
            
            suggestions = data.get('suggestions', [])
            log.debug('DaData search completed', query=query, count=len(suggestions))
            
            return suggestions
            
        except httpx.HTTPStatusError as e:
            log.error('DaData API error', status=e.response.status_code, error=str(e))
            return []
        except Exception as e:
            log.error('DaData search failed', error=str(e))
            return []
    
    async def get_by_inn(self, inn: str) -> Optional[dict]:
        """Get company data by INN."""
        suggestions = await self.find_company(inn, count=1)
        return suggestions[0] if suggestions else None
    
    async def get_by_ogrn(self, ogrn: str) -> Optional[dict]:
        """Get company data by OGRN."""
        suggestions = await self.find_company(ogrn, count=1)
        return suggestions[0] if suggestions else None
    
    async def suggest_company(self, query: str, count: int = 10) -> List[dict]:
        """
        Suggest companies by partial name.
        
        Uses suggest endpoint instead of findById.
        """
        if not self.api_key:
            log.warning('DaData API key not configured')
            return []
        
        try:
            await rate_limiter.acquire('dadata', 10, 1)
            
            response = await self.client.post(
                '/suggest/party',
                json={'query': query, 'count': count}
            )
            response.raise_for_status()
            data = response.json()
            
            return data.get('suggestions', [])
            
        except Exception as e:
            log.error('DaData suggest failed', error=str(e))
            return []
    
    async def get_affiliated_companies(self, inn: str) -> List[dict]:
        """Get affiliated companies by founder/director INN."""
        if not self.api_key:
            return []
        
        try:
            await rate_limiter.acquire('dadata', 10, 1)
            
            response = await self.client.post(
                '/findById/party',
                json={
                    'query': inn,
                    'type': 'LEGAL',
                    'branch_type': 'MAIN',
                }
            )
            response.raise_for_status()
            data = response.json()
            
            return data.get('suggestions', [])
            
        except Exception as e:
            log.error('DaData affiliated search failed', error=str(e))
            return []
    
    def parse_company_data(self, suggestion: dict) -> dict:
        """Parse DaData suggestion to structured company data."""
        data = suggestion.get('data', {})
        
        return {
            'inn': data.get('inn'),
            'ogrn': data.get('ogrn'),
            'kpp': data.get('kpp'),
            'name_full': data.get('name', {}).get('full_with_opf'),
            'name_short': data.get('name', {}).get('short_with_opf'),
            'opf': data.get('opf', {}).get('short'),
            'address': data.get('address', {}).get('value'),
            'okved': data.get('okved'),
            'okved_type': data.get('okved_type'),
            'status': data.get('state', {}).get('status'),
            'registration_date': data.get('state', {}).get('registration_date'),
            'revenue': data.get('finance', {}).get('income'),
            'expense': data.get('finance', {}).get('expense'),
            'employee_count': data.get('employee_count'),
            'director': {
                'name': data.get('management', {}).get('name'),
                'post': data.get('management', {}).get('post'),
            },
            'founders': [
                {
                    'name': f.get('name'),
                    'inn': f.get('inn'),
                    'share': f.get('share', {}).get('value'),
                }
                for f in data.get('founders', [])
            ],
            'managers': [
                {
                    'name': m.get('name'),
                    'inn': m.get('inn'),
                    'post': m.get('post'),
                }
                for m in data.get('managers', [])
            ],
        }
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
