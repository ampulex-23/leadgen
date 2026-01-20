"""
Script to re-enrich existing company identifications with new DaData fields.
"""
import asyncio
import json
from sqlalchemy import select, update
from leadgen.core.database import get_session
from leadgen.core.database.models import CompanyIdentification
from leadgen.enrichment.dadata_client import DaDataClient
from leadgen.enrichment.okved_reference import get_okved_name
from leadgen.config.logging import get_logger

log = get_logger(__name__)


async def reenrich():
    client = DaDataClient()
    
    try:
        async with get_session() as session:
            # Get all identified companies that need re-enrichment
            result = await session.execute(
                select(CompanyIdentification).where(
                    CompanyIdentification.inn.isnot(None),
                    CompanyIdentification.okved_name.is_(None)  # Missing new fields
                )
            )
            companies = result.scalars().all()
            
            print(f'Found {len(companies)} companies to re-enrich')
            
            for i, company in enumerate(companies):
                try:
                    print(f'[{i+1}/{len(companies)}] Re-enriching: {company.legal_name or company.raw_name}')
                    
                    # Fetch fresh data from DaData
                    suggestion = await client.get_by_inn(company.inn)
                    if not suggestion:
                        print(f'  -> Not found in DaData')
                        continue
                    
                    data = client.parse_company_data(suggestion)
                    director = data.get('director') or {}
                    founders = data.get('founders') or []
                    managers = data.get('managers') or []
                    
                    # Update with new fields
                    company.kpp = data.get('kpp')
                    company.legal_name_full = data.get('name_full')
                    company.opf = data.get('opf')
                    company.expense = data.get('expense')
                    company.okved_name = data.get('okved_name') or get_okved_name(company.okved)
                    # Convert timestamp to string if needed
                    reg_date = data.get('registration_date')
                    if reg_date and isinstance(reg_date, int):
                        from datetime import datetime
                        company.registration_date = datetime.fromtimestamp(reg_date / 1000).strftime('%Y-%m-%d')
                    else:
                        company.registration_date = str(reg_date) if reg_date else None
                    company.managers_json = json.dumps(managers, ensure_ascii=False) if managers else None
                    
                    # Also update existing fields if they were empty
                    if not company.revenue and data.get('revenue'):
                        company.revenue = data.get('revenue')
                    if not company.employee_count and data.get('employee_count'):
                        company.employee_count = data.get('employee_count')
                    if not company.founders_json and founders:
                        company.founders_json = json.dumps(founders, ensure_ascii=False)
                    if not company.director_name and director.get('name'):
                        company.director_name = director.get('name')
                    if not company.director_position and director.get('post'):
                        company.director_position = director.get('post')
                    
                    await session.commit()
                    print(f'  -> Updated: OKVED={data.get("okved_name")}, founders={len(founders)}, managers={len(managers)}')
                    
                    # Rate limit
                    await asyncio.sleep(0.2)
                    
                except Exception as e:
                    print(f'  -> Error: {e}')
                    continue
            
            print('Re-enrichment completed!')
            
    finally:
        await client.close()


if __name__ == '__main__':
    asyncio.run(reenrich())
