import pytest
import asyncio
from datetime import datetime
from leadgen.core.utils.rate_limiter import RateLimiter, DailyLimiter


class TestRateLimiter:
    """Tests for rate limiter."""
    
    @pytest.mark.asyncio
    async def test_acquire_within_limit(self):
        """Requests within limit should not wait."""
        limiter = RateLimiter()
        
        start = datetime.now()
        for _ in range(3):
            await limiter.acquire('test', max_requests=5, period_seconds=60)
        elapsed = (datetime.now() - start).total_seconds()
        
        assert elapsed < 1  # Should be nearly instant
    
    @pytest.mark.asyncio
    async def test_get_remaining(self):
        """Get remaining requests count."""
        limiter = RateLimiter()
        
        await limiter.acquire('test', max_requests=5, period_seconds=60)
        await limiter.acquire('test', max_requests=5, period_seconds=60)
        
        remaining = limiter.get_remaining('test', max_requests=5, period_seconds=60)
        assert remaining == 3
    
    @pytest.mark.asyncio
    async def test_reset(self):
        """Reset should clear request history."""
        limiter = RateLimiter()
        
        await limiter.acquire('test', max_requests=5, period_seconds=60)
        await limiter.acquire('test', max_requests=5, period_seconds=60)
        
        limiter.reset('test')
        remaining = limiter.get_remaining('test', max_requests=5, period_seconds=60)
        assert remaining == 5


class TestDailyLimiter:
    """Tests for daily limiter."""
    
    @pytest.mark.asyncio
    async def test_acquire_within_limit(self):
        """Requests within daily limit should be allowed."""
        limiter = DailyLimiter()
        
        result = await limiter.acquire('test', daily_limit=100)
        assert result is True
    
    @pytest.mark.asyncio
    async def test_acquire_exceeds_limit(self):
        """Requests exceeding daily limit should be denied."""
        limiter = DailyLimiter()
        
        # Use up the limit
        for _ in range(5):
            await limiter.acquire('test', daily_limit=5)
        
        # Next request should be denied
        result = await limiter.acquire('test', daily_limit=5)
        assert result is False
    
    @pytest.mark.asyncio
    async def test_get_remaining(self):
        """Get remaining daily requests."""
        limiter = DailyLimiter()
        
        await limiter.acquire('test', daily_limit=100)
        await limiter.acquire('test', daily_limit=100)
        
        remaining = limiter.get_remaining('test', daily_limit=100)
        assert remaining == 98
    
    @pytest.mark.asyncio
    async def test_get_used(self):
        """Get used daily requests."""
        limiter = DailyLimiter()
        
        await limiter.acquire('test', daily_limit=100)
        await limiter.acquire('test', daily_limit=100)
        
        used = limiter.get_used('test')
        assert used == 2


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
