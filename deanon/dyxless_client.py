"""Dyxless API client for phone/name lookup."""
import aiohttp
from typing import Optional, List, Dict, Any
from leadgen.config.logging import get_logger

log = get_logger(__name__)

DYXLESS_API_URL = 'https://api-dyxless.cfd/query'
DYXLESS_TOKEN = 'd13b9398-6e91-4698-a3f8-f4810e06548b'


class DyxlessClient:
    """Client for Dyxless API."""
    
    def __init__(self, token: str = DYXLESS_TOKEN):
        self.token = token
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _ensure_session(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def search(self, query: str, search_type: str = 'standart') -> Dict[str, Any]:
        """
        Search by phone number, name, email, etc.
        
        Args:
            query: Search query (phone, name, email, etc.)
            search_type: 'standart' (2₽) or 'telegram' (10₽)
        
        Returns:
            Dict with search results
        """
        await self._ensure_session()
        
        payload = {
            'token': self.token,
            'query': query,
            'type': search_type,
        }
        
        log.info('Dyxless search', query=query[:20] + '...' if len(query) > 20 else query, type=search_type)
        
        try:
            async with self.session.post(
                DYXLESS_API_URL,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                data = await resp.json()
                
                if not data.get('status'):
                    log.warning('Dyxless search failed', message=data.get('message'))
                    return {'status': False, 'message': data.get('message'), 'data': []}
                
                log.info('Dyxless search success', counts=data.get('counts', 0))
                return data
                
        except Exception as e:
            log.error('Dyxless API error', error=str(e))
            return {'status': False, 'message': str(e), 'data': []}
    
    async def search_by_phone(self, phone: str) -> Dict[str, Any]:
        """Search by phone number."""
        # Normalize phone
        phone = phone.replace(' ', '').replace('-', '').replace('(', '').replace(')', '')
        if phone.startswith('8') and len(phone) == 11:
            phone = '7' + phone[1:]
        if not phone.startswith('+'):
            phone = '+' + phone
        
        return await self.search(phone)
    
    async def search_by_name(self, name: str) -> Dict[str, Any]:
        """Search by full name (FIO)."""
        return await self.search(name)
    
    async def search_telegram(self, username_or_id: str) -> Dict[str, Any]:
        """Search Telegram user by username or ID."""
        return await self.search(username_or_id, search_type='telegram')
    
    def parse_results(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parse and structure search results."""
        if not data.get('status') or not data.get('data'):
            return []
        
        results = []
        for item in data['data']:
            table_name = item.get('table_name', 'unknown')
            
            parsed = {
                'source': f'dyxless:{table_name}',
                'raw': item,
            }
            
            # Extract common fields
            if 'number' in item:
                parsed['phone'] = self.normalize_phone(item['number'])
            if 'mail' in item or 'email' in item:
                parsed['email'] = item.get('mail') or item.get('email')
            if 'name' in item or 'fio' in item:
                parsed['name'] = item.get('name') or item.get('fio')
            if 'first_name' in item:
                parsed['first_name'] = item['first_name']
            if 'last_name' in item:
                parsed['last_name'] = item['last_name']
            if 'username' in item:
                parsed['telegram_username'] = item['username']
            if 'id' in item and table_name == 'telegram':
                parsed['telegram_id'] = item['id']
            if 'address' in item:
                parsed['address'] = item['address']
            if 'inn' in item:
                parsed['inn'] = str(item['inn']).strip()
            if 'snils' in item:
                parsed['snils'] = item['snils']
            if 'passport' in item:
                parsed['passport'] = item['passport']
            if 'car' in item or 'auto' in item:
                parsed['car'] = item.get('car') or item.get('auto')
            
            results.append(parsed)
        
        return results
    
    @staticmethod
    def normalize_phone(phone: str) -> str:
        """Normalize phone number to +7XXXXXXXXXX format."""
        if not phone:
            return phone
        
        # Remove all non-digit characters
        digits = ''.join(c for c in str(phone) if c.isdigit())
        
        if not digits:
            return phone
        
        # Handle different formats
        if len(digits) == 11:
            if digits.startswith('8'):
                digits = '7' + digits[1:]
            elif digits.startswith('9'):
                # Missing leading 7, like 92629104139
                digits = '7' + digits[:10]
        elif len(digits) == 10 and digits.startswith('9'):
            digits = '7' + digits
        
        return '+' + digits if not digits.startswith('+') else digits
    
    def find_best_match(
        self, 
        results: List[Dict[str, Any]], 
        director_inn: Optional[str] = None,
        director_name: Optional[str] = None,
    ) -> Optional[str]:
        """
        Find the best phone match from results.
        Priority:
        1. Exact INN match
        2. Name similarity (if AI available)
        3. First result with phone
        """
        if not results:
            return None
        
        # Priority 1: Exact INN match
        if director_inn:
            director_inn_clean = str(director_inn).strip()
            for item in results:
                if item.get('inn') and str(item['inn']).strip() == director_inn_clean:
                    if item.get('phone'):
                        log.info('Found phone by INN match', inn=director_inn_clean)
                        return item['phone']
        
        # Priority 2: Name match (simple substring for now)
        if director_name:
            name_parts = director_name.lower().split()
            for item in results:
                item_name = (item.get('name') or '').lower()
                if item_name and all(part in item_name for part in name_parts[:2]):
                    if item.get('phone'):
                        log.info('Found phone by name match', name=director_name)
                        return item['phone']
        
        # Priority 3: First result with phone
        for item in results:
            if item.get('phone'):
                log.info('Using first available phone')
                return item['phone']
        
        return None
