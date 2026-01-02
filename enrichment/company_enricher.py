from typing import Optional, List
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from leadgen.config.logging import get_logger
from leadgen.core.database.models import Company, Person
from leadgen.core.database.crud import CompanyCRUD, PersonCRUD
from .dadata_client import DaDataClient

log = get_logger(__name__)


class CompanyEnricher:
    """Enrich company data with financial info and LPR details."""
    
    def __init__(self):
        self.dadata = DaDataClient()
    
    async def enrich(self, db: AsyncSession, company: Company) -> Company:
        """
        Enrich company with additional data from DaData.
        
        Updates:
        - Financial data (revenue, expenses)
        - Employee count
        - Director and founders with personal INN
        """
        log.info('Enriching company', inn=company.inn)
        
        # Get fresh data from DaData
        suggestion = await self.dadata.get_by_inn(company.inn)
        if not suggestion:
            log.warning('No DaData data found', inn=company.inn)
            return company
        
        parsed = self.dadata.parse_company_data(suggestion)
        
        # Update company fields
        await self._update_company(db, company, parsed)
        
        # Create/update persons (director, founders)
        await self._update_persons(db, company, parsed)
        
        log.info('Company enriched', inn=company.inn)
        return company
    
    async def _update_company(self, db: AsyncSession, company: Company, data: dict) -> None:
        """Update company with enriched data."""
        update_data = {}
        
        if data.get('revenue') and not company.revenue:
            update_data['revenue'] = data['revenue']
        
        if data.get('employee_count') and not company.employee_count:
            update_data['employee_count'] = data['employee_count']
        
        if data.get('okved') and not company.okved_main:
            update_data['okved_main'] = data['okved']
        
        if data.get('status') and not company.status:
            update_data['status'] = data['status']
        
        if data.get('name_full') and not company.name:
            update_data['name'] = data['name_full']
        
        if data.get('name_short') and not company.short_name:
            update_data['short_name'] = data['name_short']
        
        if data.get('address') and not company.legal_address:
            update_data['legal_address'] = data['address']
        
        if update_data:
            update_data['updated_at'] = datetime.utcnow()
            await CompanyCRUD.update(db, company.inn, **update_data)
    
    async def _update_persons(self, db: AsyncSession, company: Company, data: dict) -> None:
        """Create or update persons (director, founders)."""
        # Process director
        director = data.get('director', {})
        if director.get('name'):
            await self._create_or_update_person(
                db,
                company_id=company.id,
                full_name=director['name'],
                position=director.get('post', 'Генеральный директор'),
                is_director=True,
                is_founder=False,
            )
        
        # Process managers (may include director with INN)
        for manager in data.get('managers', []):
            if manager.get('name'):
                await self._create_or_update_person(
                    db,
                    company_id=company.id,
                    full_name=manager['name'],
                    inn_personal=manager.get('inn'),
                    position=manager.get('post'),
                    is_director=manager.get('post', '').lower() in ['генеральный директор', 'директор'],
                    is_founder=False,
                )
        
        # Process founders
        for founder in data.get('founders', []):
            if founder.get('name'):
                # Skip if founder is a legal entity (has 10-digit INN)
                inn = founder.get('inn')
                if inn and len(inn) == 10:
                    continue
                
                await self._create_or_update_person(
                    db,
                    company_id=company.id,
                    full_name=founder['name'],
                    inn_personal=inn,
                    is_director=False,
                    is_founder=True,
                    share_percent=founder.get('share'),
                )
    
    async def _create_or_update_person(
        self,
        db: AsyncSession,
        company_id: int,
        full_name: str,
        inn_personal: str = None,
        position: str = None,
        is_director: bool = False,
        is_founder: bool = False,
        share_percent: int = None,
    ) -> Person:
        """Create or update person record."""
        # Check if person exists by INN
        if inn_personal:
            existing = await PersonCRUD.get_by_inn(db, inn_personal)
            if existing:
                # Update if needed
                return existing
        
        # Create new person
        person = await PersonCRUD.create(
            db,
            company_id=company_id,
            full_name=full_name,
            inn_personal=inn_personal,
            position=position,
            is_director=is_director,
            is_founder=is_founder,
            share_percent=share_percent,
        )
        
        log.debug('Person created', name=full_name, inn=inn_personal)
        return person
    
    async def close(self):
        """Close resources."""
        await self.dadata.close()
