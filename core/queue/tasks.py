import asyncio
from celery import shared_task

from leadgen.config.logging import get_logger

log = get_logger(__name__)


def run_async(coro):
    """Run async function in sync context."""
    loop = asyncio.get_event_loop()
    if loop.is_running():
        return asyncio.ensure_future(coro)
    return loop.run_until_complete(coro)


@shared_task(bind=True, max_retries=3)
def scrape_hh(self):
    """Scrape HeadHunter vacancies."""
    from leadgen.scrapers.hh_scraper import HHScraper
    
    log.info('Starting HH scraper task')
    try:
        scraper = HHScraper()
        result = run_async(scraper.run())
        log.info('HH scraper completed', leads_count=result)
        return result
    except Exception as e:
        log.error('HH scraper failed', error=str(e))
        self.retry(exc=e, countdown=60)


@shared_task(bind=True, max_retries=3)
def scrape_avito(self):
    """Scrape Avito listings."""
    from leadgen.scrapers.avito_scraper import AvitoScraper
    
    log.info('Starting Avito scraper task')
    try:
        scraper = AvitoScraper()
        result = run_async(scraper.run())
        log.info('Avito scraper completed', leads_count=result)
        return result
    except Exception as e:
        log.error('Avito scraper failed', error=str(e))
        self.retry(exc=e, countdown=60)


@shared_task(bind=True, max_retries=3)
def scrape_yandex_maps(self):
    """Scrape Yandex Maps organizations."""
    from leadgen.scrapers.yandex_maps import YandexMapsScraper
    
    log.info('Starting Yandex Maps scraper task')
    try:
        scraper = YandexMapsScraper()
        result = run_async(scraper.run())
        log.info('Yandex Maps scraper completed', leads_count=result)
        return result
    except Exception as e:
        log.error('Yandex Maps scraper failed', error=str(e))
        self.retry(exc=e, countdown=60)


@shared_task(bind=True, max_retries=3)
def scrape_twogis(self):
    """Scrape 2GIS organizations."""
    from leadgen.scrapers.twogis import TwoGisScraper
    
    log.info('Starting 2GIS scraper task')
    try:
        scraper = TwoGisScraper()
        result = run_async(scraper.run())
        log.info('2GIS scraper completed', leads_count=result)
        return result
    except Exception as e:
        log.error('2GIS scraper failed', error=str(e))
        self.retry(exc=e, countdown=60)


@shared_task(bind=True)
def process_new_leads(self):
    """Process new leads: identify, enrich, find contacts."""
    from leadgen.core.database import get_db, Lead
    from leadgen.core.database.crud import LeadCRUD
    from leadgen.core.database.models import LeadStatus
    from leadgen.matching.smart_matcher import SmartMatcher
    from leadgen.enrichment.company_enricher import CompanyEnricher
    from leadgen.deanon.phone_finder import PhoneFinder
    
    log.info('Starting lead processing task')
    
    async def process():
        async for db in get_db():
            # Get new leads
            leads = await LeadCRUD.get_pending(db, LeadStatus.NEW, limit=50)
            log.info('Processing leads', count=len(leads))
            
            matcher = SmartMatcher()
            enricher = CompanyEnricher()
            finder = PhoneFinder()
            
            for lead in leads:
                try:
                    # Step 1: Identify company
                    company = await matcher.match(db, lead)
                    if not company:
                        await LeadCRUD.update_status(db, lead.id, LeadStatus.FAILED, 'Company not found')
                        continue
                    
                    # Step 2: Enrich company data
                    await enricher.enrich(db, company)
                    await LeadCRUD.update_status(db, lead.id, LeadStatus.ENRICHED)
                    
                    # Step 3: Find contacts
                    contacts = await finder.find(db, company)
                    if contacts:
                        await LeadCRUD.update_status(db, lead.id, LeadStatus.CONTACT_FOUND)
                    else:
                        await LeadCRUD.update_status(db, lead.id, LeadStatus.ENRICHED)
                    
                except Exception as e:
                    log.error('Lead processing failed', lead_id=lead.id, error=str(e))
                    await LeadCRUD.update_status(db, lead.id, LeadStatus.FAILED, str(e))
            
            await db.commit()
            return len(leads)
    
    return run_async(process())


@shared_task
def export_daily_report():
    """Export daily leads to Excel."""
    from leadgen.output.excel_exporter import ExcelExporter
    
    log.info('Starting daily export task')
    exporter = ExcelExporter()
    filepath = run_async(exporter.export_daily())
    log.info('Daily export completed', filepath=filepath)
    return filepath


@shared_task
def reset_daily_counters():
    """Reset daily API usage counters."""
    from leadgen.core.database import get_db
    from leadgen.core.database.crud import AvitoAccountCRUD
    
    log.info('Resetting daily counters')
    
    async def reset():
        async for db in get_db():
            await AvitoAccountCRUD.reset_daily_counters(db)
            await db.commit()
    
    run_async(reset())
    log.info('Daily counters reset completed')


@shared_task
def send_hot_lead_notification(lead_id: int):
    """Send Telegram notification for hot lead."""
    from leadgen.output.telegram_notifier import TelegramNotifier
    
    log.info('Sending hot lead notification', lead_id=lead_id)
    notifier = TelegramNotifier()
    run_async(notifier.send_hot_lead(lead_id))
