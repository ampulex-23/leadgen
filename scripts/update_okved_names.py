"""
Script to update okved_name for existing companies using local reference.
"""
import asyncio
from sqlalchemy import select
from leadgen.core.database import get_session
from leadgen.core.database.models import CompanyIdentification
from leadgen.enrichment.okved_reference import get_okved_name


async def update_okved_names():
    async with get_session() as session:
        result = await session.execute(
            select(CompanyIdentification).where(
                CompanyIdentification.okved.isnot(None),
                CompanyIdentification.okved_name.is_(None)
            )
        )
        companies = result.scalars().all()
        
        print(f'Found {len(companies)} companies without okved_name')
        
        for company in companies:
            okved_name = get_okved_name(company.okved)
            if okved_name:
                company.okved_name = okved_name
                print(f'  {company.okved} -> {okved_name}')
        
        await session.commit()
        print('Done!')


if __name__ == '__main__':
    asyncio.run(update_okved_names())
