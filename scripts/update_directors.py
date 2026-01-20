#!/usr/bin/env python3
"""Script to update director info for already enriched companies."""

import asyncio
import json
import sys
sys.path.insert(0, '/app')

from leadgen.core.database import get_session
from leadgen.core.database.models import CompanyIdentification
from leadgen.enrichment.dadata_client import DaDataClient
from leadgen.config.logging import get_logger

log = get_logger(__name__)


async def update_directors():
    """Update director info for companies that don't have it."""
    async with get_session() as session:
        from sqlalchemy import select
        
        result = await session.execute(
            select(CompanyIdentification).where(
                CompanyIdentification.director_name.is_(None),
                CompanyIdentification.inn.isnot(None)
            )
        )
        companies = result.scalars().all()
        
        print(f'Found {len(companies)} companies without director info')
        
        if not companies:
            print('Nothing to update')
            return
        
        client = DaDataClient()
        updated = 0
        
        try:
            for company in companies:
                print(f'Processing: {company.raw_name} (INN: {company.inn})')
                
                try:
                    suggestion = await client.get_by_inn(company.inn)
                    
                    if suggestion:
                        data = client.parse_company_data(suggestion)
                        director = data.get('director') or {}
                        founders = data.get('founders') or []
                        
                        if director.get('name'):
                            company.director_name = director.get('name')
                            company.director_position = director.get('post')
                            company.founders_json = json.dumps(founders, ensure_ascii=False) if founders else None
                            updated += 1
                            print(f'  -> Director: {company.director_name}')
                        else:
                            print(f'  -> No director found')
                    else:
                        print(f'  -> Not found in DaData')
                        
                except Exception as e:
                    print(f'  -> Error: {e}')
                    continue
                    
                await asyncio.sleep(0.3)
            
            await session.commit()
            print(f'\nUpdated {updated} companies with director info')
            
        finally:
            await client.close()


if __name__ == '__main__':
    asyncio.run(update_directors())
