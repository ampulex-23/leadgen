"""Migration script to add deanon fields to company_identifications table."""
import asyncio
from sqlalchemy import text
from leadgen.core.database.session import get_engine


async def migrate():
    engine = get_engine()
    
    async with engine.begin() as conn:
        # Add deanon_results_json column
        await conn.execute(text('''
            ALTER TABLE company_identifications 
            ADD COLUMN IF NOT EXISTS deanon_results_json TEXT
        '''))
        
        # Add deanon_at column
        await conn.execute(text('''
            ALTER TABLE company_identifications 
            ADD COLUMN IF NOT EXISTS deanon_at TIMESTAMP
        '''))
        
        print('Migration completed: deanon fields added to company_identifications')


if __name__ == '__main__':
    asyncio.run(migrate())
