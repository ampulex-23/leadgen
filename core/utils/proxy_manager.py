import random
from datetime import datetime
from typing import Optional, List
import httpx

from leadgen.config import settings
from leadgen.config.logging import get_logger

log = get_logger(__name__)


class ProxyManager:
    """Manage proxy rotation for web scraping."""
    
    def __init__(self):
        self.proxies: List[dict] = []
        self.current_index = 0
        self.last_rotation = datetime.now()
    
    async def load_proxies(self) -> None:
        """Load proxies from configured URL or file."""
        if settings.proxy.list_url:
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.get(settings.proxy.list_url)
                    response.raise_for_status()
                    lines = response.text.strip().split('\n')
                    self.proxies = [self._parse_proxy(line) for line in lines if line.strip()]
                    log.info('Proxies loaded', count=len(self.proxies))
            except Exception as e:
                log.error('Failed to load proxies', error=str(e))
    
    def _parse_proxy(self, line: str) -> dict:
        """Parse proxy string to dict."""
        # Format: protocol://user:pass@host:port or host:port:user:pass
        if '://' in line:
            return {'server': line}
        
        parts = line.strip().split(':')
        if len(parts) == 4:
            host, port, user, password = parts
            return {'server': f'http://{user}:{password}@{host}:{port}'}
        elif len(parts) == 2:
            host, port = parts
            return {'server': f'http://{host}:{port}'}
        
        return {'server': line}
    
    def get_proxy(self) -> Optional[dict]:
        """Get next proxy from pool."""
        if not self.proxies:
            return None
        
        proxy = self.proxies[self.current_index]
        self.current_index = (self.current_index + 1) % len(self.proxies)
        return proxy
    
    def get_random_proxy(self) -> Optional[dict]:
        """Get random proxy from pool."""
        if not self.proxies:
            return None
        return random.choice(self.proxies)
    
    async def rotate_proxy(self, proxy: dict) -> Optional[dict]:
        """Rotate mobile proxy if rotate_url is available."""
        if 'rotate_url' in proxy and proxy['rotate_url']:
            try:
                async with httpx.AsyncClient() as client:
                    await client.get(proxy['rotate_url'])
                    log.info('Proxy rotated', proxy=proxy['server'])
            except Exception as e:
                log.error('Failed to rotate proxy', error=str(e))
        return proxy
    
    def mark_failed(self, proxy: dict) -> None:
        """Mark proxy as failed and potentially remove from pool."""
        # Find and update proxy in list
        for p in self.proxies:
            if p['server'] == proxy['server']:
                p['fail_count'] = p.get('fail_count', 0) + 1
                if p['fail_count'] >= 5:
                    self.proxies.remove(p)
                    log.warning('Proxy removed due to failures', proxy=proxy['server'])
                break
    
    def get_playwright_proxy(self) -> Optional[dict]:
        """Get proxy in Playwright format."""
        proxy = self.get_proxy()
        if not proxy:
            return None
        
        server = proxy['server']
        # Parse credentials if present
        if '@' in server:
            auth_part, host_part = server.rsplit('@', 1)
            protocol, credentials = auth_part.split('://')
            user, password = credentials.split(':')
            return {
                'server': f'{protocol}://{host_part}',
                'username': user,
                'password': password,
            }
        
        return {'server': server}
