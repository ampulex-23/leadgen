from typing import List, Optional
from datetime import datetime
import yaml
from pathlib import Path
from playwright.async_api import async_playwright, Browser, Page

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.core.database.models import LeadSource
from leadgen.core.database import AsyncSessionLocal
from leadgen.core.database.crud import AvitoAccountCRUD
from leadgen.core.utils.proxy_manager import ProxyManager
from leadgen.core.utils.captcha import CaptchaSolver
from .base import BaseScraper

log = get_logger(__name__)


class AvitoScraper(BaseScraper):
    """Avito listings scraper using Playwright."""
    
    source = LeadSource.AVITO
    BASE_URL = 'https://www.avito.ru'
    
    def __init__(self):
        super().__init__()
        self.config = self._load_config()
        self.proxy_manager = ProxyManager()
        self.captcha_solver = CaptchaSolver()
        self.browser: Optional[Browser] = None
        self.current_account = None
    
    def _load_config(self) -> dict:
        """Load scraper config from sources.yaml."""
        config_path = Path(__file__).parent.parent / 'filters' / 'sources.yaml'
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                sources = yaml.safe_load(f)
                return sources.get('sources', {}).get('avito', {})
        return {}
    
    async def _init_browser(self) -> Browser:
        """Initialize Playwright browser with proxy."""
        playwright = await async_playwright().start()
        
        proxy = self.proxy_manager.get_playwright_proxy()
        
        browser_args = {
            'headless': True,
            'args': [
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox',
            ],
        }
        
        if proxy:
            browser_args['proxy'] = proxy
        
        self.browser = await playwright.chromium.launch(**browser_args)
        return self.browser
    
    async def _get_account(self):
        """Get available Avito account for scraping."""
        async with AsyncSessionLocal() as db:
            account = await AvitoAccountCRUD.get_available(db)
            if account:
                self.current_account = account
                return account
        
        log.warning('No available Avito accounts')
        return None
    
    async def _login(self, page: Page, account) -> bool:
        """Login to Avito with account credentials."""
        try:
            await page.goto(f'{self.BASE_URL}/profile/login')
            await page.wait_for_load_state('networkidle')
            
            # Check if already logged in
            if '/profile' in page.url and '/login' not in page.url:
                return True
            
            # Fill login form
            await page.fill('input[name="login"]', account.login)
            await page.fill('input[name="password"]', account.password)
            
            # Handle captcha if present
            captcha_element = await page.query_selector('[data-marker="captcha"]')
            if captcha_element:
                log.info('Captcha detected, solving...')
                # Get captcha sitekey and solve
                sitekey = await page.evaluate('''() => {
                    const el = document.querySelector('[data-sitekey]');
                    return el ? el.getAttribute('data-sitekey') : null;
                }''')
                
                if sitekey:
                    token = await self.captcha_solver.solve_recaptcha_v2(sitekey, page.url)
                    if token:
                        await page.evaluate(f'''(token) => {{
                            document.querySelector('[name="g-recaptcha-response"]').value = token;
                        }}''', token)
            
            # Submit form
            await page.click('button[type="submit"]')
            await page.wait_for_load_state('networkidle')
            
            # Check login success
            if '/profile' in page.url and '/login' not in page.url:
                log.info('Avito login successful', account=account.login)
                return True
            
            log.error('Avito login failed', account=account.login)
            return False
            
        except Exception as e:
            log.error('Avito login error', error=str(e))
            return False
    
    async def fetch_listings(self) -> List[dict]:
        """Fetch listings from Avito."""
        all_listings = []
        
        if not self.config.get('enabled', True):
            log.info('Avito scraper disabled')
            return []
        
        # Get account
        account = await self._get_account()
        if not account:
            return []
        
        try:
            await self._init_browser()
            context = await self.browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                viewport={'width': 1920, 'height': 1080},
            )
            page = await context.new_page()
            
            # Login
            if not await self._login(page, account):
                return []
            
            # Scrape each section
            sections = self.config.get('sections', {})
            
            for section_name, section_config in sections.items():
                if not section_config.get('enabled', True):
                    continue
                
                categories = section_config.get('categories', [])
                keywords = section_config.get('keywords', [])
                
                for category in categories:
                    listings = await self._scrape_category(page, category, keywords)
                    all_listings.extend(listings)
                    
                    # Mark account as used
                    async with AsyncSessionLocal() as db:
                        await AvitoAccountCRUD.mark_used(db, account.id)
                        await db.commit()
            
            await context.close()
            
        except Exception as e:
            log.error('Avito scraping failed', error=str(e))
            
            # Mark account as blocked if needed
            if 'blocked' in str(e).lower() or 'banned' in str(e).lower():
                async with AsyncSessionLocal() as db:
                    await AvitoAccountCRUD.mark_blocked(db, account.id)
                    await db.commit()
        
        finally:
            if self.browser:
                await self.browser.close()
        
        return all_listings
    
    async def _scrape_category(self, page: Page, category: str, keywords: List[str]) -> List[dict]:
        """Scrape listings from a category."""
        listings = []
        
        try:
            url = f'{self.BASE_URL}{category}'
            await page.goto(url)
            await page.wait_for_load_state('networkidle')
            
            # Get listing items
            items = await page.query_selector_all('[data-marker="item"]')
            
            for item in items[:50]:  # Limit per category
                try:
                    listing = await self._parse_listing_element(item)
                    if listing:
                        # Filter by keywords if specified
                        if keywords:
                            title = (listing.get('title') or '').lower()
                            if not any(kw.lower() in title for kw in keywords):
                                continue
                        
                        listings.append(listing)
                        
                except Exception as e:
                    log.debug('Failed to parse listing', error=str(e))
            
            log.info('Category scraped', category=category, count=len(listings))
            
        except Exception as e:
            log.error('Failed to scrape category', category=category, error=str(e))
        
        return listings
    
    async def _parse_listing_element(self, element) -> Optional[dict]:
        """Parse listing element to dict."""
        try:
            item_id = await element.get_attribute('data-item-id')
            
            title_el = await element.query_selector('[itemprop="name"]')
            title = await title_el.inner_text() if title_el else None
            
            link_el = await element.query_selector('a[itemprop="url"]')
            link = await link_el.get_attribute('href') if link_el else None
            
            return {
                'id': item_id,
                'title': title,
                'url': f'{self.BASE_URL}{link}' if link and not link.startswith('http') else link,
            }
        except Exception:
            return None
    
    async def _get_phone(self, page: Page, listing_url: str) -> Optional[str]:
        """Get phone number from listing page."""
        try:
            await page.goto(listing_url)
            await page.wait_for_load_state('networkidle')
            
            # Click "Show phone" button
            show_phone_btn = await page.query_selector('[data-marker="item-phone-button"]')
            if show_phone_btn:
                await show_phone_btn.click()
                await page.wait_for_timeout(2000)
                
                # Get phone number
                phone_el = await page.query_selector('[data-marker="phone-popup/phone-number"]')
                if phone_el:
                    phone = await phone_el.inner_text()
                    return phone.strip()
            
        except Exception as e:
            log.debug('Failed to get phone', url=listing_url, error=str(e))
        
        return None
    
    def parse_listing(self, raw: dict) -> dict:
        """Parse Avito listing to lead data."""
        return {
            'source_id': str(raw.get('id')),
            'source_url': raw.get('url', ''),
            'company_name': raw.get('title', ''),
            'phone': raw.get('phone'),
            'address': raw.get('address'),
            'description': raw.get('title', ''),
        }
