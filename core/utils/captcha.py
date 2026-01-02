from typing import Optional
from twocaptcha import TwoCaptcha

from leadgen.config import settings
from leadgen.config.logging import get_logger

log = get_logger(__name__)


class CaptchaSolver:
    """Solve captchas using RuCaptcha (2captcha) service."""
    
    def __init__(self):
        if settings.rucaptcha.api_key:
            self.solver = TwoCaptcha(settings.rucaptcha.api_key)
        else:
            self.solver = None
            log.warning('RuCaptcha API key not configured')
    
    async def solve_recaptcha_v2(self, sitekey: str, url: str) -> Optional[str]:
        """Solve reCAPTCHA v2."""
        if not self.solver:
            return None
        
        try:
            log.info('Solving reCAPTCHA v2', url=url)
            result = self.solver.recaptcha(sitekey=sitekey, url=url)
            log.info('reCAPTCHA v2 solved')
            return result['code']
        except Exception as e:
            log.error('Failed to solve reCAPTCHA v2', error=str(e))
            return None
    
    async def solve_recaptcha_v3(self, sitekey: str, url: str, action: str = 'verify', min_score: float = 0.3) -> Optional[str]:
        """Solve reCAPTCHA v3."""
        if not self.solver:
            return None
        
        try:
            log.info('Solving reCAPTCHA v3', url=url)
            result = self.solver.recaptcha(
                sitekey=sitekey,
                url=url,
                version='v3',
                action=action,
                score=min_score
            )
            log.info('reCAPTCHA v3 solved')
            return result['code']
        except Exception as e:
            log.error('Failed to solve reCAPTCHA v3', error=str(e))
            return None
    
    async def solve_hcaptcha(self, sitekey: str, url: str) -> Optional[str]:
        """Solve hCaptcha."""
        if not self.solver:
            return None
        
        try:
            log.info('Solving hCaptcha', url=url)
            result = self.solver.hcaptcha(sitekey=sitekey, url=url)
            log.info('hCaptcha solved')
            return result['code']
        except Exception as e:
            log.error('Failed to solve hCaptcha', error=str(e))
            return None
    
    async def solve_image(self, image_path: str) -> Optional[str]:
        """Solve image captcha."""
        if not self.solver:
            return None
        
        try:
            log.info('Solving image captcha')
            result = self.solver.normal(image_path)
            log.info('Image captcha solved')
            return result['code']
        except Exception as e:
            log.error('Failed to solve image captcha', error=str(e))
            return None
    
    async def solve_image_base64(self, image_base64: str) -> Optional[str]:
        """Solve image captcha from base64."""
        if not self.solver:
            return None
        
        try:
            log.info('Solving image captcha (base64)')
            result = self.solver.normal(image_base64)
            log.info('Image captcha solved')
            return result['code']
        except Exception as e:
            log.error('Failed to solve image captcha', error=str(e))
            return None
    
    def get_balance(self) -> float:
        """Get current balance."""
        if not self.solver:
            return 0.0
        
        try:
            return float(self.solver.balance())
        except Exception as e:
            log.error('Failed to get balance', error=str(e))
            return 0.0
