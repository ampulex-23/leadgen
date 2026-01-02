from typing import List, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from playwright.async_api import async_playwright

from leadgen.config.logging import get_logger
from leadgen.core.database.models import AvitoAccount, AccountStatus
from leadgen.core.utils.proxy_manager import ProxyManager

log = get_logger(__name__)


class AccountValidator:
    """Validate Avito accounts by attempting login."""
    
    BASE_URL = 'https://www.avito.ru'
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.proxy_manager = ProxyManager()
    
    async def validate_all_pending(self) -> Tuple[int, int]:
        """
        Validate all pending accounts.
        
        Returns:
            Tuple of (valid_count, invalid_count)
        """
        result = await self.db.execute(
            select(AvitoAccount).where(AvitoAccount.status == AccountStatus.PENDING)
        )
        accounts = result.scalars().all()
        
        valid = 0
        invalid = 0
        
        for account in accounts:
            is_valid = await self.validate_account(account)
            if is_valid:
                valid += 1
            else:
                invalid += 1
        
        log.info('Validation completed', valid=valid, invalid=invalid)
        return valid, invalid
    
    async def validate_account(self, account: AvitoAccount) -> bool:
        """
        Validate single account by attempting login.
        
        Returns:
            True if account is valid, False otherwise
        """
        log.info('Validating account', login=account.login)
        
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                
                proxy = self.proxy_manager.get_playwright_proxy()
                context_args = {
                    'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                }
                if proxy:
                    context_args['proxy'] = proxy
                
                context = await browser.new_context(**context_args)
                page = await context.new_page()
                
                # Go to login page
                await page.goto(f'{self.BASE_URL}/profile/login')
                await page.wait_for_load_state('networkidle')
                
                # Fill credentials
                await page.fill('input[name="login"]', account.login)
                await page.fill('input[name="password"]', account.password)
                
                # Submit
                await page.click('button[type="submit"]')
                await page.wait_for_load_state('networkidle')
                
                # Check result
                if '/profile' in page.url and '/login' not in page.url:
                    # Success - save cookies and mark active
                    cookies = await context.cookies()
                    account.cookies = str(cookies)
                    account.status = AccountStatus.ACTIVE
                    await self.db.commit()
                    
                    log.info('Account validated successfully', login=account.login)
                    await browser.close()
                    return True
                
                # Check for specific errors
                error_el = await page.query_selector('[data-marker="login-form/error"]')
                if error_el:
                    error_text = await error_el.inner_text()
                    log.warning('Login failed', login=account.login, error=error_text)
                
                account.status = AccountStatus.INVALID
                await self.db.commit()
                
                await browser.close()
                return False
                
        except Exception as e:
            log.error('Validation error', login=account.login, error=str(e))
            return False
    
    async def revalidate_blocked(self) -> Tuple[int, int]:
        """
        Revalidate blocked accounts (they might be unblocked).
        
        Returns:
            Tuple of (recovered_count, still_blocked_count)
        """
        result = await self.db.execute(
            select(AvitoAccount).where(AvitoAccount.status == AccountStatus.BLOCKED)
        )
        accounts = result.scalars().all()
        
        recovered = 0
        still_blocked = 0
        
        for account in accounts:
            # Reset to pending for revalidation
            account.status = AccountStatus.PENDING
            await self.db.commit()
            
            is_valid = await self.validate_account(account)
            if is_valid:
                recovered += 1
            else:
                still_blocked += 1
        
        log.info('Revalidation completed', recovered=recovered, still_blocked=still_blocked)
        return recovered, still_blocked
