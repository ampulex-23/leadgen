from datetime import datetime, timedelta
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from leadgen.config.logging import get_logger
from leadgen.core.database.models import AvitoAccount, AccountStatus

log = get_logger(__name__)


class AvitoAccountManager:
    """Manage Avito accounts for scraping."""
    
    MAX_REQUESTS_PER_DAY = 50
    COOLDOWN_HOURS = 2
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_available_account(self) -> Optional[AvitoAccount]:
        """Get an available account for scraping."""
        result = await self.db.execute(
            select(AvitoAccount)
            .where(
                AvitoAccount.status == AccountStatus.ACTIVE,
                AvitoAccount.requests_today < self.MAX_REQUESTS_PER_DAY
            )
            .order_by(AvitoAccount.requests_today.asc())
            .limit(1)
        )
        account = result.scalar_one_or_none()
        
        if not account:
            # Check for accounts on cooldown that can be reactivated
            await self._check_cooldown_accounts()
            
            # Try again
            result = await self.db.execute(
                select(AvitoAccount)
                .where(
                    AvitoAccount.status == AccountStatus.ACTIVE,
                    AvitoAccount.requests_today < self.MAX_REQUESTS_PER_DAY
                )
                .order_by(AvitoAccount.requests_today.asc())
                .limit(1)
            )
            account = result.scalar_one_or_none()
        
        return account
    
    async def mark_used(self, account: AvitoAccount) -> None:
        """Mark account as used (increment counter)."""
        account.last_used = datetime.utcnow()
        account.requests_today += 1
        
        if account.requests_today >= self.MAX_REQUESTS_PER_DAY:
            account.status = AccountStatus.COOLDOWN
            account.blocked_until = datetime.utcnow() + timedelta(hours=self.COOLDOWN_HOURS)
            log.info('Account on cooldown', login=account.login)
        
        await self.db.commit()
    
    async def mark_blocked(self, account: AvitoAccount, reason: str = None) -> None:
        """Mark account as blocked."""
        account.status = AccountStatus.BLOCKED
        log.warning('Account blocked', login=account.login, reason=reason)
        await self.db.commit()
    
    async def _check_cooldown_accounts(self) -> None:
        """Reactivate accounts that finished cooldown."""
        now = datetime.utcnow()
        
        await self.db.execute(
            update(AvitoAccount)
            .where(
                AvitoAccount.status == AccountStatus.COOLDOWN,
                AvitoAccount.blocked_until <= now
            )
            .values(status=AccountStatus.ACTIVE)
        )
        await self.db.commit()
    
    async def import_accounts(self, file_path: str) -> int:
        """
        Import accounts from file.
        
        Format: login:password:phone (phone optional)
        """
        imported = 0
        
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                parts = line.split(':')
                if len(parts) < 2:
                    continue
                
                login = parts[0]
                password = parts[1]
                phone = parts[2] if len(parts) > 2 else None
                
                # Check if exists
                result = await self.db.execute(
                    select(AvitoAccount).where(AvitoAccount.login == login)
                )
                if result.scalar_one_or_none():
                    continue
                
                account = AvitoAccount(
                    login=login,
                    password=password,
                    phone=phone,
                    status=AccountStatus.PENDING,
                    requests_today=0,
                )
                self.db.add(account)
                imported += 1
        
        await self.db.commit()
        log.info('Accounts imported', count=imported)
        return imported
    
    async def get_stats(self) -> dict:
        """Get account statistics."""
        from sqlalchemy import func
        
        total = await self.db.execute(select(func.count(AvitoAccount.id)))
        active = await self.db.execute(
            select(func.count(AvitoAccount.id))
            .where(AvitoAccount.status == AccountStatus.ACTIVE)
        )
        blocked = await self.db.execute(
            select(func.count(AvitoAccount.id))
            .where(AvitoAccount.status == AccountStatus.BLOCKED)
        )
        cooldown = await self.db.execute(
            select(func.count(AvitoAccount.id))
            .where(AvitoAccount.status == AccountStatus.COOLDOWN)
        )
        pending = await self.db.execute(
            select(func.count(AvitoAccount.id))
            .where(AvitoAccount.status == AccountStatus.PENDING)
        )
        
        return {
            'total': total.scalar(),
            'active': active.scalar(),
            'blocked': blocked.scalar(),
            'cooldown': cooldown.scalar(),
            'pending': pending.scalar(),
        }
    
    async def reset_daily_counters(self) -> None:
        """Reset daily request counters for all accounts."""
        await self.db.execute(
            update(AvitoAccount).values(requests_today=0)
        )
        await self.db.commit()
        log.info('Daily counters reset')
