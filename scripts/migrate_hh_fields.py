"""Migration script to add HH fields to company_identifications table."""
import asyncio
from sqlalchemy import text
from leadgen.core.database.session import get_engine


async def migrate():
    engine = get_engine()
    
    async with engine.begin() as conn:
        # Add hh_industries_json column
        await conn.execute(text('''
            ALTER TABLE company_identifications 
            ADD COLUMN IF NOT EXISTS hh_industries_json TEXT
        '''))
        
        # Add hh_site_url column
        await conn.execute(text('''
            ALTER TABLE company_identifications 
            ADD COLUMN IF NOT EXISTS hh_site_url VARCHAR(500)
        '''))
        
        # Add hh_employer_id column
        await conn.execute(text('''
            ALTER TABLE company_identifications 
            ADD COLUMN IF NOT EXISTS hh_employer_id VARCHAR(20)
        '''))
        
        print('Migration completed: HH fields added to company_identifications')


if __name__ == '__main__':
    asyncio.run(migrate())
