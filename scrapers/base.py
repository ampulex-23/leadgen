from abc import ABC, abstractmethod
from typing import List, Optional, Any
from datetime import datetime

from leadgen.config.logging import get_logger
from leadgen.core.database import AsyncSessionLocal
from leadgen.core.database.models import Lead, LeadSource, LeadStatus
from leadgen.core.database.crud import LeadCRUD

log = get_logger(__name__)


class BaseScraper(ABC):
    """Base class for all scrapers."""
    
    source: LeadSource = None
    
    def __init__(self):
        self.leads_created = 0
        self.leads_skipped = 0
        self.errors = 0
    
    @abstractmethod
    async def fetch_listings(self) -> List[dict]:
        """Fetch raw listings from source. Must be implemented by subclasses."""
        pass
    
    @abstractmethod
    def parse_listing(self, raw: dict) -> dict:
        """Parse raw listing to lead data. Must be implemented by subclasses."""
        pass
    
    async def run(self) -> int:
        """Run the scraper and return number of new leads."""
        log.info('Starting scraper', source=self.source.value if self.source else 'unknown')
        start_time = datetime.now()
        
        try:
            listings = await self.fetch_listings()
            log.info('Fetched listings', count=len(listings))
            
            async with AsyncSessionLocal() as db:
                for raw in listings:
                    try:
                        await self.process_listing(db, raw)
                    except Exception as e:
                        self.errors += 1
                        log.error('Failed to process listing', error=str(e))
                
                await db.commit()
            
            duration = (datetime.now() - start_time).total_seconds()
            log.info(
                'Scraper completed',
                source=self.source.value if self.source else 'unknown',
                created=self.leads_created,
                skipped=self.leads_skipped,
                errors=self.errors,
                duration_seconds=duration
            )
            
            return self.leads_created
            
        except Exception as e:
            log.error('Scraper failed', source=self.source.value if self.source else 'unknown', error=str(e))
            raise
    
    async def process_listing(self, db, raw: dict) -> Optional[Lead]:
        """Process a single listing."""
        data = self.parse_listing(raw)
        
        if not data or not data.get('source_id'):
            return None
        
        # Check for duplicates
        if await LeadCRUD.exists(db, self.source, data['source_id']):
            self.leads_skipped += 1
            return None
        
        # Create lead
        lead = await LeadCRUD.create(
            db,
            source=self.source,
            source_url=data.get('source_url', ''),
            source_id=data.get('source_id'),
            raw_company_name=data.get('company_name'),
            raw_phone=data.get('phone'),
            raw_address=data.get('address'),
            raw_description=data.get('description'),
            status=LeadStatus.NEW,
        )
        
        self.leads_created += 1
        log.debug('Lead created', lead_id=lead.id, source_id=data['source_id'])
        
        return lead
    
    def should_skip(self, data: dict) -> bool:
        """Check if listing should be skipped based on stopwords."""
        from leadgen.config.constants import STOPWORDS_AGENCIES
        
        company_name = (data.get('company_name') or '').lower()
        description = (data.get('description') or '').lower()
        
        for stopword in STOPWORDS_AGENCIES:
            if stopword in company_name or stopword in description:
                return True
        
        return False
