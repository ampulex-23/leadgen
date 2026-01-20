#!/usr/bin/env python3
"""Script to manually add a lead to the database."""

import asyncio
import sys
sys.path.insert(0, '/app')

from leadgen.core.database import get_session
from leadgen.core.database.models import Lead, LeadSource, LeadStatus


async def add_lead(
    source_url: str,
    source_id: str,
    company_name: str,
    address: str = None,
    description: str = None,
    phone: str = None,
):
    async with get_session() as session:
        lead = Lead(
            source=LeadSource.HH,
            source_url=source_url,
            source_id=source_id,
            raw_company_name=company_name,
            raw_address=address,
            raw_description=description,
            raw_phone=phone,
            status=LeadStatus.NEW,
        )
        session.add(lead)
        await session.commit()
        print(f'Lead added with ID: {lead.id}')
        return lead.id


if __name__ == '__main__':
    lead_id = asyncio.run(add_lead(
        source_url='https://hh.ru/vacancy/129419938',
        source_id='129419938',
        company_name='Lobster Lab',
        address='Сочи, удалённо',
        description='AI-First Middle/Senior Backend Developer (Node.js/TypeScript)',
    ))
