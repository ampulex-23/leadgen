from datetime import date
from sqlalchemy.ext.asyncio import AsyncSession

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.core.database.crud import ApiUsageCRUD

log = get_logger(__name__)


class BudgetManager:
    """Manage API budget for de-anonymization services."""
    
    API_NAME = 'vektor'
    
    def __init__(self):
        self.daily_limit = settings.vektor.daily_limit
    
    async def can_make_request(self, db: AsyncSession) -> bool:
        """Check if we can make another request within budget."""
        used = await ApiUsageCRUD.get_today_usage(db, self.API_NAME)
        
        if used >= self.daily_limit:
            log.warning('Daily limit reached', used=used, limit=self.daily_limit)
            return False
        
        return True
    
    async def record_request(self, db: AsyncSession, cost: int = 0) -> None:
        """Record API request usage."""
        await ApiUsageCRUD.increment(db, self.API_NAME, cost)
        await db.commit()
    
    async def get_remaining(self, db: AsyncSession) -> int:
        """Get remaining requests for today."""
        used = await ApiUsageCRUD.get_today_usage(db, self.API_NAME)
        return max(0, self.daily_limit - used)
    
    async def get_stats(self, db: AsyncSession) -> dict:
        """Get budget statistics."""
        used = await ApiUsageCRUD.get_today_usage(db, self.API_NAME)
        remaining = max(0, self.daily_limit - used)
        
        return {
            'api': self.API_NAME,
            'date': date.today().isoformat(),
            'daily_limit': self.daily_limit,
            'used': used,
            'remaining': remaining,
            'usage_percent': round(used / self.daily_limit * 100, 1) if self.daily_limit > 0 else 0,
        }
