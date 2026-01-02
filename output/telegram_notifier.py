from typing import Optional
import httpx

from leadgen.config import settings
from leadgen.config.logging import get_logger
from leadgen.core.database import AsyncSessionLocal
from leadgen.core.database.models import Lead, Company, Person, Contact

log = get_logger(__name__)


class TelegramNotifier:
    """Send notifications via Telegram Bot API."""
    
    BASE_URL = 'https://api.telegram.org/bot'
    
    def __init__(self):
        self.token = settings.telegram.bot_token
        self.chat_id = settings.telegram.chat_id
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def send_message(self, text: str, parse_mode: str = 'Markdown') -> bool:
        """Send text message to configured chat."""
        if not self.token or not self.chat_id:
            log.warning('Telegram not configured')
            return False
        
        try:
            response = await self.client.post(
                f'{self.BASE_URL}{self.token}/sendMessage',
                json={
                    'chat_id': self.chat_id,
                    'text': text,
                    'parse_mode': parse_mode,
                    'disable_web_page_preview': True,
                }
            )
            response.raise_for_status()
            log.debug('Telegram message sent')
            return True
            
        except Exception as e:
            log.error('Failed to send Telegram message', error=str(e))
            return False
    
    async def send_hot_lead(self, lead_id: int) -> bool:
        """Send notification about hot lead with contacts."""
        async with AsyncSessionLocal() as db:
            from sqlalchemy import select
            from sqlalchemy.orm import selectinload
            
            result = await db.execute(
                select(Lead)
                .where(Lead.id == lead_id)
                .options(
                    selectinload(Lead.company)
                    .selectinload(Company.persons)
                    .selectinload(Person.contacts)
                )
            )
            lead = result.scalar_one_or_none()
            
            if not lead:
                return False
        
        # Format message
        company = lead.company
        
        # Get LPR info
        lpr_info = ''
        phones_info = ''
        
        if company and company.persons:
            for person in company.persons:
                if person.is_director or person.contacts:
                    lpr_info = f'👤 *ЛПР:* {person.full_name or "Н/Д"}'
                    if person.position:
                        lpr_info += f' ({person.position})'
                    
                    if person.contacts:
                        phones = [c.phone for c in person.contacts]
                        phones_info = f'📱 *Телефоны:* {", ".join(phones)}'
                    break
        
        revenue_info = ''
        if company and company.revenue:
            revenue_mln = company.revenue / 1_000_000
            revenue_info = f'💰 *Выручка:* {revenue_mln:.1f} млн руб'
        
        message = f'''🔥 *Новый горячий лид!*

🏢 *Компания:* {company.name if company else lead.raw_company_name or 'Н/Д'}
📋 *ИНН:* `{company.inn if company else 'Н/Д'}`
{revenue_info}
{lpr_info}
{phones_info}

🔗 *Источник:* [{lead.source.value if lead.source else 'Н/Д'}]({lead.source_url})
'''
        
        return await self.send_message(message.strip())
    
    async def send_daily_report(self, stats: dict) -> bool:
        """Send daily statistics report."""
        message = f'''📊 *Ежедневный отчёт LeadGen*

📅 *Дата:* {stats.get('date', 'Н/Д')}

📥 *Собрано лидов:*
• HH.ru: {stats.get('hh_leads', 0)}
• Avito: {stats.get('avito_leads', 0)}
• Яндекс.Карты: {stats.get('yandex_leads', 0)}
• 2ГИС: {stats.get('twogis_leads', 0)}
• *Всего:* {stats.get('total_leads', 0)}

✅ *Обработано:*
• Идентифицировано: {stats.get('identified', 0)}
• С контактами: {stats.get('with_contacts', 0)}
• Экспортировано: {stats.get('exported', 0)}

💳 *Использование API:*
• VEKTOR: {stats.get('vektor_used', 0)}/{stats.get('vektor_limit', 1000)}
• DaData: {stats.get('dadata_used', 0)}

📁 *Файл отчёта:* {stats.get('export_file', 'Н/Д')}
'''
        
        return await self.send_message(message)
    
    async def send_error_alert(self, error_type: str, error_message: str) -> bool:
        """Send error alert."""
        message = f'''⚠️ *Ошибка LeadGen*

*Тип:* {error_type}
*Сообщение:* {error_message}
'''
        
        return await self.send_message(message)
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
