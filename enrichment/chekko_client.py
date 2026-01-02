from typing import Optional, List
import httpx

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.core.utils.rate_limiter import rate_limiter

log = get_logger(__name__)


class ChekkoClient:
    """Chekko API client for company data enrichment (alternative to DaData)."""
    
    BASE_URL = 'https://api.chekko.ru/v1'
    
    def __init__(self):
        self.api_key = getattr(settings, 'chekko_api_key', None)
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Authorization': f'Bearer {self.api_key}' if self.api_key else '',
            },
            timeout=30.0,
        )
    
    async def get_company(self, inn: str) -> Optional[dict]:
        """
        Get company data by INN.
        
        Returns full company profile including:
        - Basic info (name, address, status)
        - Financial data (revenue, profit)
        - Management (director, founders)
        - Contacts (phones, emails, websites)
        """
        if not self.api_key:
            log.warning('Chekko API key not configured')
            return None
        
        try:
            await rate_limiter.acquire('chekko', 5, 1)  # 5 requests per second
            
            response = await self.client.get(f'/company/{inn}')
            response.raise_for_status()
            data = response.json()
            
            log.debug('Chekko company fetched', inn=inn)
            return data
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                log.debug('Company not found in Chekko', inn=inn)
            else:
                log.error('Chekko API error', status=e.response.status_code, error=str(e))
            return None
        except Exception as e:
            log.error('Chekko request failed', error=str(e))
            return None
    
    async def search_companies(self, query: str, limit: int = 10) -> List[dict]:
        """Search companies by name or INN."""
        if not self.api_key:
            return []
        
        try:
            await rate_limiter.acquire('chekko', 5, 1)
            
            response = await self.client.get(
                '/search',
                params={'q': query, 'limit': limit}
            )
            response.raise_for_status()
            data = response.json()
            
            return data.get('items', [])
            
        except Exception as e:
            log.error('Chekko search failed', error=str(e))
            return []
    
    async def get_contacts(self, inn: str) -> dict:
        """Get company contacts (phones, emails, websites)."""
        if not self.api_key:
            return {}
        
        try:
            await rate_limiter.acquire('chekko', 5, 1)
            
            response = await self.client.get(f'/company/{inn}/contacts')
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            log.error('Chekko contacts failed', error=str(e))
            return {}
    
    async def get_financials(self, inn: str) -> dict:
        """Get company financial data."""
        if not self.api_key:
            return {}
        
        try:
            await rate_limiter.acquire('chekko', 5, 1)
            
            response = await self.client.get(f'/company/{inn}/financials')
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            log.error('Chekko financials failed', error=str(e))
            return {}
    
    async def get_management(self, inn: str) -> dict:
        """Get company management (director, founders)."""
        if not self.api_key:
            return {}
        
        try:
            await rate_limiter.acquire('chekko', 5, 1)
            
            response = await self.client.get(f'/company/{inn}/management')
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            log.error('Chekko management failed', error=str(e))
            return {}
    
    def parse_company_data(self, data: dict) -> dict:
        """Parse Chekko response to unified format."""
        return {
            'inn': data.get('inn'),
            'ogrn': data.get('ogrn'),
            'kpp': data.get('kpp'),
            'name_full': data.get('full_name'),
            'name_short': data.get('short_name'),
            'opf': data.get('opf'),
            'address': data.get('legal_address'),
            'okved': data.get('main_okved'),
            'status': data.get('status'),
            'registration_date': data.get('registration_date'),
            'revenue': data.get('revenue'),
            'profit': data.get('profit'),
            'employee_count': data.get('employees'),
            'director': data.get('director'),
            'founders': data.get('founders', []),
            'phones': data.get('phones', []),
            'emails': data.get('emails', []),
            'websites': data.get('websites', []),
        }
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
