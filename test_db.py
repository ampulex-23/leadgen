"""Test database connection and insert."""
import asyncio
import os

async def test_db():
    print(f'DATABASE_URL: {os.environ.get("DATABASE_URL", "NOT SET")}')
    
    from leadgen.core.database import get_session
    from leadgen.core.database.models import Lead, LeadSource, LeadStatus
    
    try:
        async with get_session() as db:
            # Create test lead
            lead = Lead(
                source=LeadSource.HH,
                source_id='test_123',
                source_url='https://test.com',
                raw_company_name='Test Company',
                status=LeadStatus.NEW,
            )
            db.add(lead)
            await db.flush()
            print(f'SUCCESS: Created lead with id={lead.id}')
            
            # Delete test lead
            await db.delete(lead)
            print('SUCCESS: Deleted test lead')
            
    except Exception as e:
        print(f'ERROR: {type(e).__name__}: {e}')
        raise

if __name__ == '__main__':
    asyncio.run(test_db())
