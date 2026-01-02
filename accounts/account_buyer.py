from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from leadgen.config.logging import get_logger
from .avito_accounts import AvitoAccountManager

log = get_logger(__name__)


class AccountBuyer:
    """Monitor account pool and notify when replenishment needed."""
    
    # Known marketplaces for account purchase
    MARKETPLACES = [
        'accsmarket.com',
        'darkstore.biz',
        'lolz.guru',
    ]
    
    def __init__(self, min_accounts: int = 10, auto_notify: bool = True):
        self.min_accounts = min_accounts
        self.auto_notify = auto_notify
    
    async def check_and_notify(self, db: AsyncSession) -> dict:
        """
        Check account pool and notify if replenishment needed.
        
        Returns:
            dict with pool status and recommendation
        """
        manager = AvitoAccountManager(db)
        stats = await manager.get_stats()
        
        active_count = stats['active']
        
        result = {
            'stats': stats,
            'needs_replenishment': False,
            'needed_count': 0,
            'message': None,
        }
        
        if active_count < self.min_accounts:
            needed = self.min_accounts - active_count
            result['needs_replenishment'] = True
            result['needed_count'] = needed
            result['message'] = f'Low account pool: {active_count} active, need {needed} more'
            
            log.warning(result['message'])
            
            if self.auto_notify:
                await self._send_notification(result['message'])
        
        return result
    
    async def _send_notification(self, message: str) -> None:
        """Send notification to admin about low account pool."""
        from leadgen.output.telegram_notifier import TelegramNotifier
        
        try:
            notifier = TelegramNotifier()
            await notifier.send_message(f'⚠️ *Avito Accounts Alert*\n\n{message}')
        except Exception as e:
            log.error('Failed to send notification', error=str(e))
    
    def get_purchase_instructions(self) -> str:
        """Get instructions for purchasing accounts."""
        return f'''
# Инструкция по закупке аккаунтов Avito

## Рекомендуемые площадки:
{chr(10).join(f'- {m}' for m in self.MARKETPLACES)}

## Требования к аккаунтам:
- Возраст: минимум 1 месяц
- Верификация: желательно с привязанным телефоном
- Регион: Россия
- Формат: login:password:phone

## После покупки:
1. Сохраните аккаунты в файл accounts.txt
2. Импортируйте через команду:
   python -m leadgen.cli import-accounts accounts.txt
3. Запустите валидацию:
   python -m leadgen.cli validate-accounts
'''
