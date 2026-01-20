"""
Migration script to add new fields to company_identifications table.
Run this on the server to update the database schema.
"""
import asyncio
from sqlalchemy import text
from leadgen.core.database import get_session


async def migrate():
    async with get_session() as session:
        # Add new columns if they don't exist
        columns_to_add = [
            ('kpp', 'VARCHAR(9)'),
            ('legal_name_full', 'VARCHAR(1000)'),
            ('opf', 'VARCHAR(100)'),
            ('expense', 'BIGINT'),
            ('okved_name', 'VARCHAR(500)'),
            ('registration_date', 'VARCHAR(20)'),
            ('managers_json', 'TEXT'),
        ]
        
        for column_name, column_type in columns_to_add:
            try:
                await session.execute(text(
                    f'ALTER TABLE company_identifications ADD COLUMN IF NOT EXISTS {column_name} {column_type}'
                ))
                print(f'Added column: {column_name}')
            except Exception as e:
                print(f'Column {column_name} might already exist or error: {e}')
        
        await session.commit()
        print('Migration completed!')


if __name__ == '__main__':
    asyncio.run(migrate())
