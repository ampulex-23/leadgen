import random
import asyncio
from typing import Optional, Dict
import httpx

from leadgen.config.logging import get_logger

log = get_logger(__name__)

# Random User-Agents for anti-detection
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]


def get_random_user_agent() -> str:
    """Get random User-Agent string."""
    return random.choice(USER_AGENTS)


def get_random_headers() -> Dict[str, str]:
    """Get randomized headers for anti-detection."""
    return {
        'User-Agent': get_random_user_agent(),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
    }


async def random_delay(min_seconds: float = 2.0, max_seconds: float = 7.0) -> None:
    """Add random delay between requests."""
    delay = random.uniform(min_seconds, max_seconds)
    log.debug('Random delay', seconds=round(delay, 2))
    await asyncio.sleep(delay)


async def soft_request(
    url: str,
    client: Optional[httpx.AsyncClient] = None,
    method: str = 'GET',
    min_delay: float = 2.0,
    max_delay: float = 7.0,
    **kwargs
) -> httpx.Response:
    """
    Make a 'soft' request with random delay and headers.
    
    Args:
        url: Target URL
        client: Optional httpx client (creates new if not provided)
        method: HTTP method
        min_delay: Minimum delay before request
        max_delay: Maximum delay before request
        **kwargs: Additional arguments for httpx request
    
    Returns:
        httpx.Response
    """
    # Random delay
    await random_delay(min_delay, max_delay)
    
    # Merge headers
    headers = get_random_headers()
    if 'headers' in kwargs:
        headers.update(kwargs.pop('headers'))
    
    # Make request
    close_client = False
    if client is None:
        client = httpx.AsyncClient(timeout=30.0)
        close_client = True
    
    try:
        response = await client.request(method, url, headers=headers, **kwargs)
        return response
    finally:
        if close_client:
            await client.aclose()


class SoftSession:
    """Session with built-in anti-detection measures."""
    
    def __init__(
        self,
        min_delay: float = 2.0,
        max_delay: float = 7.0,
        proxy: Optional[str] = None,
    ):
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.proxy = proxy
        self.client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        self.client = httpx.AsyncClient(
            timeout=30.0,
            proxy=self.proxy,
            follow_redirects=True,
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()
    
    async def get(self, url: str, **kwargs) -> httpx.Response:
        """Make GET request with anti-detection."""
        return await soft_request(
            url,
            client=self.client,
            method='GET',
            min_delay=self.min_delay,
            max_delay=self.max_delay,
            **kwargs
        )
    
    async def post(self, url: str, **kwargs) -> httpx.Response:
        """Make POST request with anti-detection."""
        return await soft_request(
            url,
            client=self.client,
            method='POST',
            min_delay=self.min_delay,
            max_delay=self.max_delay,
            **kwargs
        )
