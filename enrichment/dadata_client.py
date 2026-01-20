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
        data = suggestion.get('data') or {}
        name_data = data.get('name') or {}
        opf_data = data.get('opf') or {}
        address_data = data.get('address') or {}
        state_data = data.get('state') or {}
        finance_data = data.get('finance') or {}
        management_data = data.get('management') or {}
        founders_list = data.get('founders') or []
        managers_list = data.get('managers') or []
        okveds_list = data.get('okveds') or []
        
        # Get main OKVED name from okveds list or local reference
        okved_name = None
        main_okved = data.get('okved')
        if main_okved:
            # Try from okveds list first (if available in paid plan)
            if okveds_list:
                for okved_item in okveds_list:
                    if okved_item.get('code') == main_okved and okved_item.get('main'):
                        okved_name = okved_item.get('name')
                        break
            # Fallback to local reference
            if not okved_name:
                from leadgen.enrichment.okved_reference import get_okved_name
                okved_name = get_okved_name(main_okved)
        
        return {
            'inn': data.get('inn'),
            'ogrn': data.get('ogrn'),
            'kpp': data.get('kpp'),
            'name_full': name_data.get('full_with_opf'),
            'name_short': name_data.get('short_with_opf'),
            'opf': opf_data.get('short'),
            'opf_full': opf_data.get('full'),
            'address': address_data.get('value'),
            'okved': data.get('okved'),
            'okved_name': okved_name,
            'okveds': [
                {
                    'code': o.get('code'),
                    'name': o.get('name'),
                    'main': o.get('main', False),
                }
                for o in okveds_list
            ],
            'status': state_data.get('status'),
            'registration_date': self._format_timestamp(state_data.get('registration_date')),
            'liquidation_date': self._format_timestamp(state_data.get('liquidation_date')),
            'revenue': finance_data.get('income'),
            'expense': finance_data.get('expense'),
            'debt': finance_data.get('debt'),
            'penalty': finance_data.get('penalty'),
            'employee_count': data.get('employee_count'),
            'branch_count': data.get('branch_count'),
            'director': {
                'name': management_data.get('name'),
                'post': management_data.get('post'),
                'inn': management_data.get('inn'),
            },
            'founders': [
                {
                    'name': f.get('name'),
                    'inn': f.get('inn'),
                    'share': (f.get('share') or {}).get('value'),
                    'type': f.get('type'),
                }
                for f in founders_list
            ],
            'managers': [
                {
                    'name': m.get('name'),
                    'inn': m.get('inn'),
                    'post': m.get('post'),
                    'type': m.get('type'),
                }
                for m in managers_list
            ],
        }
    
    def _format_timestamp(self, timestamp) -> str | None:
        """Convert DaData timestamp (milliseconds) to date string."""
        if not timestamp:
            return None
        if isinstance(timestamp, int):
            from datetime import datetime
            return datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d')
        return str(timestamp)
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
