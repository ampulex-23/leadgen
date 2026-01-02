import asyncio
from datetime import datetime, timedelta
from collections import defaultdict
from typing import Dict

from leadgen.config.logging import get_logger

log = get_logger(__name__)


class RateLimiter:
    """Rate limiter for API calls."""
    
    def __init__(self):
        self._requests: Dict[str, list] = defaultdict(list)
        self._locks: Dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
    
    async def acquire(self, key: str, max_requests: int, period_seconds: int = 60) -> None:
        """
        Wait until rate limit allows a new request.
        
        Args:
            key: Identifier for the rate limit (e.g., 'hh', 'dadata')
            max_requests: Maximum requests allowed in the period
            period_seconds: Time period in seconds
        """
        async with self._locks[key]:
            now = datetime.now()
            cutoff = now - timedelta(seconds=period_seconds)
            
            # Remove old requests
            self._requests[key] = [t for t in self._requests[key] if t > cutoff]
            
            # Wait if at limit
            while len(self._requests[key]) >= max_requests:
                oldest = self._requests[key][0]
                wait_time = (oldest + timedelta(seconds=period_seconds) - now).total_seconds()
                if wait_time > 0:
                    log.debug('Rate limit reached, waiting', key=key, wait_seconds=wait_time)
                    await asyncio.sleep(wait_time + 0.1)
                
                now = datetime.now()
                cutoff = now - timedelta(seconds=period_seconds)
                self._requests[key] = [t for t in self._requests[key] if t > cutoff]
            
            # Record this request
            self._requests[key].append(now)
    
    def get_remaining(self, key: str, max_requests: int, period_seconds: int = 60) -> int:
        """Get remaining requests in current period."""
        now = datetime.now()
        cutoff = now - timedelta(seconds=period_seconds)
        current = len([t for t in self._requests[key] if t > cutoff])
        return max(0, max_requests - current)
    
    def reset(self, key: str) -> None:
        """Reset rate limit for a key."""
        self._requests[key] = []


class DailyLimiter:
    """Daily limit tracker for API calls."""
    
    def __init__(self):
        self._counts: Dict[str, int] = defaultdict(int)
        self._dates: Dict[str, datetime] = {}
        self._locks: Dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
    
    async def acquire(self, key: str, daily_limit: int) -> bool:
        """
        Check if daily limit allows a new request.
        
        Returns:
            True if request is allowed, False if limit exceeded
        """
        async with self._locks[key]:
            today = datetime.now().date()
            
            # Reset if new day
            if key not in self._dates or self._dates[key].date() != today:
                self._counts[key] = 0
                self._dates[key] = datetime.now()
            
            if self._counts[key] >= daily_limit:
                log.warning('Daily limit exceeded', key=key, limit=daily_limit)
                return False
            
            self._counts[key] += 1
            return True
    
    def get_remaining(self, key: str, daily_limit: int) -> int:
        """Get remaining requests for today."""
        today = datetime.now().date()
        
        if key not in self._dates or self._dates[key].date() != today:
            return daily_limit
        
        return max(0, daily_limit - self._counts[key])
    
    def get_used(self, key: str) -> int:
        """Get used requests for today."""
        today = datetime.now().date()
        
        if key not in self._dates or self._dates[key].date() != today:
            return 0
        
        return self._counts[key]


# Global instances
rate_limiter = RateLimiter()
daily_limiter = DailyLimiter()
