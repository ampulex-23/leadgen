from typing import List, Optional
import asyncio
import re

from telethon import TelegramClient
from telethon.tl.types import Message

from leadgen.config import settings
from leadgen.config.logging import get_logger

log = get_logger(__name__)


class VektorClient:
    """VEKTOR Bot client for contact de-anonymization via Telegram."""
    
    BOT_USERNAME = '@VEKTOR_MPFey_Robot'
    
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
            
            log.info('VEKTOR search completed', phones_found=len(phones))
            return phones
            
        except Exception as e:
            log.error('VEKTOR search failed', error=str(e))
            return []
    
    async def search_by_fio(self, fio: str, region: str = None) -> List[str]:
        """
        Search for phone numbers by full name.
        
        Args:
            fio: Full name (Фамилия Имя Отчество)
            region: Optional region to narrow search
            
        Returns:
            List of found phone numbers
        """
        query = f'{fio} {region}' if region else fio
        log.info('VEKTOR search by FIO', fio=fio[:10] + '...')
        
        try:
            client = await self._ensure_client()
            
            await client.send_message(self.BOT_USERNAME, query)
            response = await self._wait_for_response(client)
            phones = self._extract_phones(response)
            
            log.info('VEKTOR FIO search completed', phones_found=len(phones))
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
        """Wait for bot response."""
        await asyncio.sleep(3)  # Give bot time to process
        
        # Get last message from bot
        messages = await client.get_messages(self.BOT_USERNAME, limit=1)
        
        if messages and messages[0].text:
            return messages[0].text
        
        # Wait longer if no response
        for _ in range(self.response_timeout // 3):
            await asyncio.sleep(3)
            messages = await client.get_messages(self.BOT_USERNAME, limit=1)
            if messages and messages[0].text:
                return messages[0].text
        
        return ''
    
    def _extract_phones(self, text: str) -> List[str]:
        """Extract phone numbers from response text."""
        if not text:
            return []
        
        # Pattern for Russian phone numbers
        pattern = r'\+?7[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}'
        phones = re.findall(pattern, text)
        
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
    
    async def close(self):
        """Close Telegram client."""
        if self.client and self.client.is_connected():
            await self.client.disconnect()
