from typing import List, Optional
import asyncio
import re

from telethon import TelegramClient
from telethon.tl.types import Message

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.deanon.ai_matcher import AIContactMatcher

log = get_logger(__name__)


class VektorClient:
    """VEKTOR Bot client for contact de-anonymization via Telegram."""
    
    BOT_USERNAME = '@VEKTOR_UZlSW_Robot'
    
    def __init__(self):
        self.api_id = settings.telegram.api_id
        self.api_hash = settings.telegram.api_hash
        self.response_timeout = settings.vektor.response_timeout
        self.client: Optional[TelegramClient] = None
        self._session_name = 'vektor_session'
    
    async def _ensure_client(self) -> TelegramClient:
        """Ensure Telegram client is connected."""
        if self.client is None:
            if not self.api_id or not self.api_hash:
                raise ValueError('Telegram API credentials not configured')
            
            self.client = TelegramClient(
                self._session_name,
                int(self.api_id),
                self.api_hash
            )
        
        if not self.client.is_connected():
            await self.client.start()
        
        return self.client
    
    async def search_by_inn(self, inn: str) -> List[str]:
        """
        Search for phone numbers by personal INN.
        
        Args:
            inn: Personal INN (12 digits)
            
        Returns:
            List of found phone numbers
        """
        log.info('VEKTOR search by INN', inn=inn[:4] + '****')
        
        try:
            client = await self._ensure_client()
            
            # Send query to bot
            await client.send_message(self.BOT_USERNAME, inn)
            
            # Wait for response
            response = await self._wait_for_response(client)
            
            # Extract phones from response
            phones = self._extract_phones(response)
            
            log.info('VEKTOR search completed', phones_found=len(phones), raw_response=response[:500] if response else 'empty')
            return phones
            
        except Exception as e:
            log.error('VEKTOR search failed', error=str(e))
            return []
    
    async def search_by_fio(
        self, 
        fio: str, 
        region: str = None,
        company_name: str = None,
        use_ai_matching: bool = True,
    ) -> List[str]:
        """
        Search for phone numbers by full name.
        
        Args:
            fio: Full name (Фамилия Имя Отчество)
            region: Optional region to narrow search
            company_name: Optional company name for AI matching context
            use_ai_matching: Use AI to match results (recommended for common names)
            
        Returns:
            List of found phone numbers
        """
        query = f'{fio} {region}' if region else fio
        log.info('VEKTOR search by FIO', fio=fio[:10] + '...')
        
        try:
            client = await self._ensure_client()
            
            await client.send_message(self.BOT_USERNAME, query)
            response = await self._wait_for_response(client)
            
            log.info('VEKTOR FIO search raw response', response_length=len(response) if response else 0)
            
            # Use AI matching if enabled and we have a response
            if use_ai_matching and response and len(response) > 50:
                ai_matcher = AIContactMatcher()
                try:
                    result = await ai_matcher.extract_director_contacts(
                        director_name=fio,
                        vektor_response=response,
                        company_name=company_name,
                    )
                    phones = result.get('phones', [])
                    confidence = result.get('confidence', 0)
                    
                    log.info(
                        'VEKTOR FIO search with AI matching',
                        phones_found=len(phones),
                        confidence=confidence,
                    )
                    
                    if phones:
                        return phones
                finally:
                    await ai_matcher.close()
            
            # Fallback to regex extraction
            phones = self._extract_phones(response)
            log.info('VEKTOR FIO search completed (regex)', phones_found=len(phones))
            return phones
            
        except Exception as e:
            log.error('VEKTOR FIO search failed', error=str(e))
            return []
    
    async def search_by_phone(self, phone: str) -> dict:
        """
        Search for person info by phone number.
        
        Args:
            phone: Phone number
            
        Returns:
            Dict with found information
        """
        log.info('VEKTOR search by phone')
        
        try:
            client = await self._ensure_client()
            
            await client.send_message(self.BOT_USERNAME, phone)
            response = await self._wait_for_response(client)
            
            return {
                'raw_response': response,
                'phones': self._extract_phones(response),
            }
            
        except Exception as e:
            log.error('VEKTOR phone search failed', error=str(e))
            return {}
    
    async def _wait_for_response(self, client: TelegramClient) -> str:
        """Wait for bot response and collect all messages."""
        await asyncio.sleep(4)  # Give bot time to process
        
        # Get multiple last messages from bot (bot sends multiple messages)
        messages = await client.get_messages(self.BOT_USERNAME, limit=5)
        
        # Combine all recent messages (within last 30 seconds)
        combined_text = []
        for msg in messages:
            if msg and msg.text:
                combined_text.append(msg.text)
        
        if combined_text:
            return '\n'.join(combined_text)
        
        # Wait longer if no response
        for _ in range(self.response_timeout // 3):
            await asyncio.sleep(3)
            messages = await client.get_messages(self.BOT_USERNAME, limit=5)
            combined_text = []
            for msg in messages:
                if msg and msg.text:
                    combined_text.append(msg.text)
            if combined_text:
                return '\n'.join(combined_text)
        
        return ''
    
    def _extract_phones(self, text: str) -> List[str]:
        """Extract phone numbers from response text."""
        if not text:
            return []
        
        # Patterns for Russian phone numbers (various formats from VEKTOR)
        patterns = [
            r'\+?7[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}',  # +7 (XXX) XXX-XX-XX
            r'7\d{10}',  # 7XXXXXXXXXX (11 digits starting with 7)
            r'79\d{9}',  # 79XXXXXXXXX
            r'8\d{10}',  # 8XXXXXXXXXX
        ]
        
        phones = []
        for pattern in patterns:
            phones.extend(re.findall(pattern, text))
        
        # Normalize phones
        normalized = [self._normalize_phone(p) for p in phones]
        
        # Remove duplicates while preserving order
        seen = set()
        unique = []
        for phone in normalized:
            if phone not in seen:
                seen.add(phone)
                unique.append(phone)
        
        return unique
    
    def _normalize_phone(self, phone: str) -> str:
        """Normalize phone number to +7XXXXXXXXXX format."""
        digits = re.sub(r'\D', '', phone)
        
        if len(digits) == 11:
            if digits[0] in ('7', '8'):
                return f'+7{digits[1:]}'
        elif len(digits) == 10:
            return f'+7{digits}'
        
        return phone
    
    async def get_balance(self) -> dict:
        """
        Get VEKTOR bot balance by sending /balance command.
        
        Returns:
            Dict with balance info
        """
        log.info('VEKTOR get balance')
        
        try:
            client = await self._ensure_client()
            
            await client.send_message(self.BOT_USERNAME, '/balance')
            response = await self._wait_for_response(client)
            
            balance = self._parse_balance(response)
            log.info('VEKTOR balance retrieved', balance=balance, raw_response=response[:300] if response else 'empty')
            
            return {
                'success': True,
                'balance': balance,
                'raw_response': response,
            }
            
        except Exception as e:
            log.error('VEKTOR get balance failed', error=str(e))
            return {
                'success': False,
                'error': str(e),
            }
    
    def _parse_balance(self, text: str) -> float:
        """Parse balance from bot response."""
        if not text:
            return 0.0
        
        # Try to find balance patterns like "Баланс: 100" or "100 руб" or just numbers
        patterns = [
            r'[Бб]аланс[:\s]+(\d+(?:[.,]\d+)?)',
            r'(\d+(?:[.,]\d+)?)\s*(?:руб|₽|RUB)',
            r'(\d+(?:[.,]\d+)?)\s*(?:запрос|req)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = match.group(1).replace(',', '.')
                return float(value)
        
        return 0.0
    
    async def close(self):
        """Close Telegram client."""
        try:
            if self.client and self.client.is_connected():
                await self.client.disconnect()
        except Exception as e:
            log.warning('Error closing Telegram client', error=str(e))
