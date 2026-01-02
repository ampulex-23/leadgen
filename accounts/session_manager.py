import json
from datetime import datetime
from typing import Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from leadgen.config.logging import get_logger
from leadgen.core.database.models import AvitoAccount, AccountStatus

log = get_logger(__name__)


class SessionManager:
    """Manage browser sessions and cookies for Avito accounts."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def save_cookies(self, account_id: int, cookies: list) -> None:
        """Save cookies for account."""
        cookies_json = json.dumps(cookies, ensure_ascii=False)
        
        await self.db.execute(
            update(AvitoAccount)
            .where(AvitoAccount.id == account_id)
            .values(cookies=cookies_json)
        )
        await self.db.commit()
        log.debug('Cookies saved', account_id=account_id)
    
    async def get_cookies(self, account_id: int) -> Optional[list]:
        """Get saved cookies for account."""
        result = await self.db.execute(
            select(AvitoAccount.cookies).where(AvitoAccount.id == account_id)
        )
        cookies_json = result.scalar_one_or_none()
        
        if cookies_json:
            return json.loads(cookies_json)
        return None
    
    async def clear_cookies(self, account_id: int) -> None:
        """Clear cookies for account."""
        await self.db.execute(
            update(AvitoAccount)
            .where(AvitoAccount.id == account_id)
            .values(cookies=None)
        )
        await self.db.commit()
    
    async def validate_session(self, account_id: int) -> bool:
        """
        Validate if saved session is still valid.
        
        Returns True if session can be used, False if re-login needed.
        """
        cookies = await self.get_cookies(account_id)
        
        if not cookies:
            return False
        
        # Check for essential cookies
        cookie_names = {c.get('name') for c in cookies}
        required_cookies = {'sessid', 'u'}  # Avito session cookies
        
        if not required_cookies.issubset(cookie_names):
            return False
        
        # Check expiration
        for cookie in cookies:
            if cookie.get('name') in required_cookies:
                expires = cookie.get('expires')
                if expires and expires < datetime.utcnow().timestamp():
                    return False
        
        return True
    
    async def get_account_with_valid_session(self) -> Optional[AvitoAccount]:
        """Get an active account with valid session."""
        result = await self.db.execute(
            select(AvitoAccount)
            .where(
                AvitoAccount.status == AccountStatus.ACTIVE,
                AvitoAccount.cookies.isnot(None)
            )
            .order_by(AvitoAccount.requests_today.asc())
        )
        
        for account in result.scalars():
            if await self.validate_session(account.id):
                return account
        
        return None
