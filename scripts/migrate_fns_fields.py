"""Migration script to add new FNS fields to company_identifications table."""
import asyncio
from sqlalchemy import text
from leadgen.core.database.session import get_engine


async def migrate():
    engine = get_engine()
    async with engine.begin() as conn:
        columns = [
            ('address_region', 'VARCHAR(10)'),
            ('director_inn', 'VARCHAR(12)'),
            ('capital_sum', 'BIGINT'),
            ('capital_type', 'VARCHAR(100)'),
            ('taxes_json', 'TEXT'),
            ('activities_json', 'TEXT'),
            ('phones_json', 'TEXT'),
            ('emails_json', 'TEXT'),
            ('websites_json', 'TEXT'),
            ('tax_system', 'VARCHAR(50)'),
            ('entity_type', 'VARCHAR(10)'),
        ]
        
        # Alter existing columns to be wider
        alter_columns = [
            ('status', 'VARCHAR(200)'),
        ]
        
        for col_name, col_type in alter_columns:
            try:
                await conn.execute(text(
                    f'ALTER TABLE company_identifications ALTER COLUMN {col_name} TYPE {col_type}'
                ))
                print(f'Altered column: {col_name} to {col_type}')
            except Exception as e:
                print(f'Column {col_name} alter failed: {e}')
        
        for col_name, col_type in columns:
            try:
                await conn.execute(text(
                    f'ALTER TABLE company_identifications ADD COLUMN IF NOT EXISTS {col_name} {col_type}'
                ))
                print(f'Added column: {col_name}')
            except Exception as e:
                print(f'Column {col_name} might already exist: {e}')
        
        print('Migration completed!')


if __name__ == '__main__':
    asyncio.run(migrate())
