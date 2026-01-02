"""
LeadGen CLI - Command line interface for system management.

Usage:
    python -m leadgen.cli <command> [options]

Commands:
    init-db             Initialize database tables
    import-accounts     Import Avito accounts from file
    validate-accounts   Validate pending Avito accounts
    scrape-hh           Run HeadHunter scraper manually
    export-daily        Export daily leads to Excel
    stats               Show system statistics
"""

import asyncio
import sys
from pathlib import Path

import click

sys.path.insert(0, str(Path(__file__).parent.parent))

from leadgen.config.logging import setup_logging, get_logger
from leadgen.core.database import init_db, AsyncSessionLocal

log = get_logger(__name__)


@click.group()
def cli():
    """LeadGen System CLI"""
    setup_logging(debug=True)


@cli.command()
def init_database():
    """Initialize database tables."""
    async def run():
        log.info('Initializing database...')
        await init_db()
        log.info('Database initialized successfully')
    
    asyncio.run(run())


@cli.command()
@click.argument('filepath', type=click.Path(exists=True))
def import_accounts(filepath: str):
    """Import Avito accounts from file (format: login:password:phone)."""
    async def run():
        from leadgen.accounts.avito_accounts import AvitoAccountManager
        
        async with AsyncSessionLocal() as db:
            manager = AvitoAccountManager(db)
            count = await manager.import_accounts(filepath)
            click.echo(f'Imported {count} accounts')
    
    asyncio.run(run())


@cli.command()
def validate_accounts():
    """Validate pending Avito accounts."""
    async def run():
        from leadgen.accounts.account_validator import AccountValidator
        
        async with AsyncSessionLocal() as db:
            validator = AccountValidator(db)
            valid, invalid = await validator.validate_all_pending()
            click.echo(f'Validation complete: {valid} valid, {invalid} invalid')
    
    asyncio.run(run())


@cli.command()
def scrape_hh():
    """Run HeadHunter scraper manually."""
    async def run():
        from leadgen.scrapers.hh_scraper import HHScraper
        
        scraper = HHScraper()
        count = await scraper.run()
        click.echo(f'Scraped {count} new leads from HH')
        await scraper.close()
    
    asyncio.run(run())


@cli.command()
def export_daily():
    """Export today's leads to Excel."""
    async def run():
        from leadgen.output.excel_exporter import ExcelExporter
        
        exporter = ExcelExporter()
        filepath = await exporter.export_daily()
        click.echo(f'Exported to: {filepath}')
    
    asyncio.run(run())


@cli.command()
def stats():
    """Show system statistics."""
    async def run():
        from sqlalchemy import select, func
        from leadgen.core.database.models import Lead, Company, Contact, AvitoAccount, LeadStatus
        from leadgen.accounts.avito_accounts import AvitoAccountManager
        from leadgen.deanon.budget_manager import BudgetManager
        
        async with AsyncSessionLocal() as db:
            # Lead stats
            total_leads = await db.execute(select(func.count(Lead.id)))
            new_leads = await db.execute(
                select(func.count(Lead.id)).where(Lead.status == LeadStatus.NEW)
            )
            with_contacts = await db.execute(
                select(func.count(Lead.id)).where(Lead.status == LeadStatus.CONTACT_FOUND)
            )
            
            # Company stats
            total_companies = await db.execute(select(func.count(Company.id)))
            
            # Contact stats
            total_contacts = await db.execute(select(func.count(Contact.id)))
            
            # Account stats
            account_manager = AvitoAccountManager(db)
            account_stats = await account_manager.get_stats()
            
            # Budget stats
            budget_manager = BudgetManager()
            budget_stats = await budget_manager.get_stats(db)
        
        click.echo('\n=== LeadGen Statistics ===\n')
        click.echo(f'Leads:')
        click.echo(f'  Total: {total_leads.scalar()}')
        click.echo(f'  New (pending): {new_leads.scalar()}')
        click.echo(f'  With contacts: {with_contacts.scalar()}')
        click.echo(f'\nCompanies: {total_companies.scalar()}')
        click.echo(f'Contacts: {total_contacts.scalar()}')
        click.echo(f'\nAvito Accounts:')
        click.echo(f'  Total: {account_stats["total"]}')
        click.echo(f'  Active: {account_stats["active"]}')
        click.echo(f'  Blocked: {account_stats["blocked"]}')
        click.echo(f'\nVEKTOR Budget:')
        click.echo(f'  Used today: {budget_stats["used"]}/{budget_stats["daily_limit"]}')
        click.echo(f'  Remaining: {budget_stats["remaining"]}')
    
    asyncio.run(run())


@cli.command()
def process_leads():
    """Process pending leads (identify, enrich, find contacts)."""
    async def run():
        from leadgen.core.database.crud import LeadCRUD
        from leadgen.core.database.models import LeadStatus
        from leadgen.matching.smart_matcher import SmartMatcher
        from leadgen.enrichment.company_enricher import CompanyEnricher
        from leadgen.deanon.phone_finder import PhoneFinder
        
        async with AsyncSessionLocal() as db:
            leads = await LeadCRUD.get_pending(db, LeadStatus.NEW, limit=50)
            click.echo(f'Processing {len(leads)} leads...')
            
            matcher = SmartMatcher()
            enricher = CompanyEnricher()
            finder = PhoneFinder()
            
            processed = 0
            for lead in leads:
                try:
                    company = await matcher.match(db, lead)
                    if company:
                        await enricher.enrich(db, company)
                        await finder.find(db, company)
                        processed += 1
                except Exception as e:
                    click.echo(f'Error processing lead {lead.id}: {e}')
            
            await db.commit()
            click.echo(f'Processed {processed} leads')
    
    asyncio.run(run())


if __name__ == '__main__':
    cli()
