from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession

from leadgen.config.logging import get_logger
from leadgen.core.database.models import Lead, Company
from leadgen.core.database.crud import CompanyCRUD
from leadgen.enrichment.dadata_client import DaDataClient
from .inn_extractor import INNExtractor
from .domain_analyzer import DomainAnalyzer
from .scoring import MatchScorer

log = get_logger(__name__)


class SmartMatcher:
    """Smart matching algorithm to identify companies from leads."""
    
    def __init__(self):
        self.dadata = DaDataClient()
        self.inn_extractor = INNExtractor()
        self.domain_analyzer = DomainAnalyzer()
        self.scorer = MatchScorer()
    
    async def match(self, db: AsyncSession, lead: Lead) -> Optional[Company]:
        """
        Match lead to company using multiple strategies.
        
        Strategy order:
        1. Extract INN/OGRN from description
        2. Analyze website domain
        3. Search by company name with geo-filter
        4. Score and select best match
        """
        log.info('Matching lead', lead_id=lead.id, company_name=lead.raw_company_name)
        
        # Strategy 1: Extract INN from description
        inn = self.inn_extractor.extract_inn(lead.raw_description or '')
        if inn:
            company = await self._get_or_create_by_inn(db, inn)
            if company:
                lead.company_id = company.id
                lead.matching_score = 100
                return company
        
        # Strategy 2: Analyze domain if URL present
        if lead.source_url:
            domain = self._extract_domain(lead.source_url)
            if domain:
                inn = await self.domain_analyzer.find_inn_by_domain(domain)
                if inn:
                    company = await self._get_or_create_by_inn(db, inn)
                    if company:
                        lead.company_id = company.id
                        lead.matching_score = 90
                        return company
        
        # Strategy 3: Search by company name
        if lead.raw_company_name:
            candidates = await self.dadata.find_company(
                query=lead.raw_company_name,
                count=5
            )
            
            if candidates:
                # Apply geo-filter if address available
                if lead.raw_address:
                    candidates = self._filter_by_geo(candidates, lead.raw_address)
                
                # Score candidates
                best_match = self.scorer.select_best(
                    candidates,
                    lead.raw_company_name,
                    lead.raw_description
                )
                
                if best_match:
                    inn = best_match.get('data', {}).get('inn')
                    if inn:
                        company = await self._get_or_create_by_inn(db, inn, best_match)
                        if company:
                            lead.company_id = company.id
                            lead.matching_score = best_match.get('score', 50)
                            return company
        
        log.warning('No match found', lead_id=lead.id)
        return None
    
    async def _get_or_create_by_inn(
        self,
        db: AsyncSession,
        inn: str,
        dadata_response: dict = None
    ) -> Optional[Company]:
        """Get existing company or create from DaData."""
        # Check if exists
        company = await CompanyCRUD.get_by_inn(db, inn)
        if company:
            return company
        
        # Get data from DaData if not provided
        if not dadata_response:
            suggestions = await self.dadata.find_company(query=inn, count=1)
            if suggestions:
                dadata_response = suggestions[0]
        
        if not dadata_response:
            return None
        
        # Create company
        data = dadata_response.get('data', {})
        company, _ = await CompanyCRUD.get_or_create(
            db,
            inn=inn,
            ogrn=data.get('ogrn'),
            name=data.get('name', {}).get('full_with_opf'),
            short_name=data.get('name', {}).get('short_with_opf'),
            legal_address=data.get('address', {}).get('value'),
            okved_main=data.get('okved'),
            status=data.get('state', {}).get('status'),
        )
        
        return company
    
    def _extract_domain(self, url: str) -> Optional[str]:
        """Extract domain from URL."""
        import re
        match = re.search(r'https?://(?:www\.)?([^/]+)', url)
        return match.group(1) if match else None
    
    def _filter_by_geo(self, candidates: List[dict], address: str) -> List[dict]:
        """Filter candidates by geographic location."""
        address_lower = address.lower()
        
        # Extract city from address
        cities = ['москва', 'санкт-петербург', 'екатеринбург', 'новосибирск', 'казань']
        target_city = None
        for city in cities:
            if city in address_lower:
                target_city = city
                break
        
        if not target_city:
            return candidates
        
        # Filter by city
        filtered = []
        for candidate in candidates:
            candidate_address = candidate.get('data', {}).get('address', {}).get('value', '').lower()
            if target_city in candidate_address:
                filtered.append(candidate)
        
        return filtered if filtered else candidates
