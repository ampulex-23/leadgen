from typing import Optional
import httpx
import re

from leadgen.config.logging import get_logger

log = get_logger(__name__)


class DomainAnalyzer:
    """Analyze website domains to find company INN."""
    
    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=10.0,
            follow_redirects=True,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
        )
    
    async def find_inn_by_domain(self, domain: str) -> Optional[str]:
        """
        Find company INN by analyzing website.
        
        Strategies:
        1. Check WHOIS data
        2. Scrape website footer/contacts page
        3. Check meta tags
        """
        log.debug('Analyzing domain', domain=domain)
        
        # Try to find INN on website
        inn = await self._scrape_website_for_inn(domain)
        if inn:
            return inn
        
        return None
    
    async def _scrape_website_for_inn(self, domain: str) -> Optional[str]:
        """Scrape website for INN in footer or contacts."""
        urls_to_check = [
            f'https://{domain}',
            f'https://{domain}/contacts',
            f'https://{domain}/about',
            f'https://{domain}/kontakty',
            f'https://{domain}/o-kompanii',
        ]
        
        inn_pattern = re.compile(r'ИНН[:\s]*(\d{10})', re.IGNORECASE)
        
        for url in urls_to_check:
            try:
                response = await self.client.get(url)
                if response.status_code == 200:
                    text = response.text
                    
                    # Search for INN
                    match = inn_pattern.search(text)
                    if match:
                        inn = match.group(1)
                        if self._validate_inn(inn):
                            log.info('Found INN on website', domain=domain, inn=inn)
                            return inn
                    
            except Exception as e:
                log.debug('Failed to fetch URL', url=url, error=str(e))
                continue
        
        return None
    
    def _validate_inn(self, inn: str) -> bool:
        """Validate 10-digit INN."""
        if len(inn) != 10:
            return False
        
        try:
            coefficients = [2, 4, 10, 3, 5, 9, 4, 6, 8]
            checksum = sum(int(inn[i]) * coefficients[i] for i in range(9))
            control = checksum % 11 % 10
            return control == int(inn[9])
        except (ValueError, IndexError):
            return False
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
