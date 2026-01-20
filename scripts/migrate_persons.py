"""Migration script to add person_identifications table."""
import asyncio
from sqlalchemy import text
from leadgen.core.database.session import get_engine


async def migrate():
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS person_identifications (
                id SERIAL PRIMARY KEY,
                inn VARCHAR(12) UNIQUE NOT NULL,
                full_name VARCHAR(500),
                ogrnip VARCHAR(15),
                ip_status VARCHAR(100),
                ip_registration_date VARCHAR(20),
                ip_termination_date VARCHAR(20),
                ip_address TEXT,
                ip_okved VARCHAR(10),
                ip_okved_name VARCHAR(500),
                email VARCHAR(255),
                related_companies_json TEXT,
                created_at TIMESTAMP DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )
        '''))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS idx_person_inn ON person_identifications(inn)'))
        print('Migration completed: person_identifications table created')


if __name__ == '__main__':
    asyncio.run(migrate())
