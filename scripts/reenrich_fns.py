"""Script to re-enrich existing companies with FNS API data."""
import asyncio
import json
from sqlalchemy import select
from leadgen.core.database import get_session
from leadgen.core.database.models import CompanyIdentification
from leadgen.enrichment.fns_client import FNSClient


async def reenrich():
    client = FNSClient()
    
    try:
        async with get_session() as session:
            result = await session.execute(
                select(CompanyIdentification).where(CompanyIdentification.inn.isnot(None))
            )
            companies = result.scalars().all()
            
            print(f'Found {len(companies)} companies to re-enrich')
            
            for i, company in enumerate(companies, 1):
                print(f'[{i}/{len(companies)}] Re-enriching: {company.raw_name} (INN: {company.inn})')
                
                try:
                    data = await client.get_company_by_inn(company.inn)
                    if not data:
                        print(f'  -> Not found in FNS')
                        continue
                    
                    parsed = client.parse_company_data(data)
                    founders = parsed.get('founders') or []
                    taxes = parsed.get('taxes') or []
                    activities = parsed.get('activities') or []
                    phones = parsed.get('phones') or []
                    emails = parsed.get('emails') or []
                    websites = parsed.get('websites') or []
                    
                    # Update all fields
                    company.kpp = parsed.get('kpp')
                    company.legal_name = parsed.get('name_short') or parsed.get('name_full')
                    company.legal_name_full = parsed.get('name_full')
                    company.opf = parsed.get('okopf')
                    company.legal_address = parsed.get('address')
                    company.address_region = parsed.get('address_region')
                    company.revenue = int(parsed.get('income')) if parsed.get('income') else None
                    company.expense = int(parsed.get('expense')) if parsed.get('expense') else None
                    company.employee_count = parsed.get('employee_count')
                    company.okved = parsed.get('okved')
                    company.okved_name = parsed.get('okved_name')
                    company.status = parsed.get('status')
                    company.registration_date = parsed.get('registration_date')
                    company.director_name = parsed.get('director_name')
                    company.director_position = parsed.get('director_position')
                    company.director_inn = parsed.get('director_inn')
                    company.founders_json = json.dumps(founders, ensure_ascii=False) if founders else None
                    company.capital_sum = int(parsed.get('capital_sum')) if parsed.get('capital_sum') else None
                    company.capital_type = parsed.get('capital_type')
                    company.taxes_json = json.dumps(taxes, ensure_ascii=False) if taxes else None
                    company.activities_json = json.dumps(activities, ensure_ascii=False) if activities else None
                    company.phones_json = json.dumps(phones, ensure_ascii=False) if phones else None
                    company.emails_json = json.dumps(emails, ensure_ascii=False) if emails else None
                    company.websites_json = json.dumps(websites, ensure_ascii=False) if websites else None
                    company.tax_system = parsed.get('tax_system')
                    company.entity_type = parsed.get('entity_type')
                    
                    print(f'  -> Updated: founders={len(founders)}, taxes={len(taxes)}, activities={len(activities)}')
                    
                except Exception as e:
                    print(f'  -> Error: {e}')
                
                # Small delay to avoid rate limiting
                await asyncio.sleep(0.3)
            
            await session.commit()
            print('Re-enrichment completed!')
    finally:
        await client.close()


if __name__ == '__main__':
    asyncio.run(reenrich())
