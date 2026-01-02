from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from leadgen.config.logging import get_logger
from leadgen.core.database.models import Company, Person, Contact
from leadgen.core.database.crud import PersonCRUD, ContactCRUD
from .vektor_client import VektorClient
from .budget_manager import BudgetManager

log = get_logger(__name__)


class PhoneFinder:
    """Find phone numbers for company LPR (decision makers)."""
    
    def __init__(self):
        self.vektor = VektorClient()
        self.budget = BudgetManager()
    
    async def find(self, db: AsyncSession, company: Company) -> List[Contact]:
        """
        Find phone numbers for company's decision makers.
        
        Strategy:
        1. First try director (most valuable)
        2. If not found, try founders
        3. Cache results to avoid duplicate lookups
        """
        log.info('Finding contacts', company_inn=company.inn)
        
        contacts = []
        
        # Check budget
        if not await self.budget.can_make_request(db):
            log.warning('Daily budget exceeded')
            return contacts
        
        # Get company persons
        persons = await PersonCRUD.get_company_persons(db, company.id)
        
        if not persons:
            log.warning('No persons found for company', company_inn=company.inn)
            return contacts
        
        # Sort: directors first, then founders by share
        sorted_persons = sorted(
            persons,
            key=lambda p: (not p.is_director, not p.is_founder, -(p.share_percent or 0))
        )
        
        for person in sorted_persons:
            # Check if already has contacts
            existing = await ContactCRUD.get_person_contacts(db, person.id)
            if existing:
                contacts.extend(existing)
                continue
            
            # Try to find phones
            phones = await self._find_person_phones(db, person)
            
            if phones:
                # Save contacts
                for phone in phones:
                    contact = await ContactCRUD.create(
                        db,
                        person_id=person.id,
                        phone=phone,
                        source='vektor',
                    )
                    contacts.append(contact)
                
                # Found contacts for director - can stop here to save budget
                if person.is_director:
                    log.info('Director contacts found', count=len(phones))
                    break
        
        log.info('Contact search completed', total_contacts=len(contacts))
        return contacts
    
    async def _find_person_phones(self, db: AsyncSession, person: Person) -> List[str]:
        """Find phones for a specific person."""
        phones = []
        
        # Strategy 1: Search by personal INN (most accurate)
        if person.inn_personal:
            # Check budget before each request
            if not await self.budget.can_make_request(db):
                return phones
            
            phones = await self.vektor.search_by_inn(person.inn_personal)
            await self.budget.record_request(db)
            
            if phones:
                log.debug('Phones found by INN', person=person.full_name, count=len(phones))
                return phones
        
        # Strategy 2: Search by full name (less accurate, may return multiple)
        if person.full_name and not phones:
            if not await self.budget.can_make_request(db):
                return phones
            
            phones = await self.vektor.search_by_fio(person.full_name)
            await self.budget.record_request(db)
            
            if phones:
                log.debug('Phones found by FIO', person=person.full_name, count=len(phones))
                # Take only first few to avoid false positives
                return phones[:3]
        
        return phones
    
    async def close(self):
        """Close resources."""
        await self.vektor.close()
