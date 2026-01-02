from datetime import datetime, date
from typing import Optional, List, Sequence
from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from .models import (
    Company, Lead, Person, Contact, AvitoAccount, ProxyServer, ApiUsage,
    LeadStatus, LeadSource, AccountStatus
)


class CompanyCRUD:
    @staticmethod
    async def get_by_inn(db: AsyncSession, inn: str) -> Optional[Company]:
        result = await db.execute(select(Company).where(Company.inn == inn))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Company:
        company = Company(**kwargs)
        db.add(company)
        await db.flush()
        return company
    
    @staticmethod
    async def update(db: AsyncSession, inn: str, **kwargs) -> Optional[Company]:
        await db.execute(
            update(Company).where(Company.inn == inn).values(**kwargs)
        )
        return await CompanyCRUD.get_by_inn(db, inn)
    
    @staticmethod
    async def get_or_create(db: AsyncSession, inn: str, **kwargs) -> tuple[Company, bool]:
        company = await CompanyCRUD.get_by_inn(db, inn)
        if company:
            return company, False
        company = await CompanyCRUD.create(db, inn=inn, **kwargs)
        return company, True


class LeadCRUD:
    @staticmethod
    async def get_by_source_id(db: AsyncSession, source: LeadSource, source_id: str) -> Optional[Lead]:
        result = await db.execute(
            select(Lead).where(Lead.source == source, Lead.source_id == source_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def exists(db: AsyncSession, source: LeadSource, source_id: str) -> bool:
        result = await db.execute(
            select(func.count(Lead.id)).where(Lead.source == source, Lead.source_id == source_id)
        )
        return result.scalar() > 0
    
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Lead:
        lead = Lead(**kwargs)
        db.add(lead)
        await db.flush()
        return lead
    
    @staticmethod
    async def update_status(db: AsyncSession, lead_id: int, status: LeadStatus, error_message: str = None) -> None:
        values = {'status': status, 'processed_at': datetime.utcnow()}
        if error_message:
            values['error_message'] = error_message
        await db.execute(update(Lead).where(Lead.id == lead_id).values(**values))
    
    @staticmethod
    async def get_pending(db: AsyncSession, status: LeadStatus, limit: int = 100) -> Sequence[Lead]:
        result = await db.execute(
            select(Lead).where(Lead.status == status).order_by(Lead.created_at).limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_today_count(db: AsyncSession, source: LeadSource = None) -> int:
        today = date.today()
        query = select(func.count(Lead.id)).where(func.date(Lead.created_at) == today)
        if source:
            query = query.where(Lead.source == source)
        result = await db.execute(query)
        return result.scalar()


class PersonCRUD:
    @staticmethod
    async def get_by_inn(db: AsyncSession, inn_personal: str) -> Optional[Person]:
        result = await db.execute(select(Person).where(Person.inn_personal == inn_personal))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Person:
        person = Person(**kwargs)
        db.add(person)
        await db.flush()
        return person
    
    @staticmethod
    async def get_company_persons(db: AsyncSession, company_id: int) -> Sequence[Person]:
        result = await db.execute(
            select(Person).where(Person.company_id == company_id)
        )
        return result.scalars().all()


class ContactCRUD:
    @staticmethod
    async def get_by_phone(db: AsyncSession, phone: str) -> Optional[Contact]:
        result = await db.execute(select(Contact).where(Contact.phone == phone))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Contact:
        contact = Contact(**kwargs)
        db.add(contact)
        await db.flush()
        return contact
    
    @staticmethod
    async def get_person_contacts(db: AsyncSession, person_id: int) -> Sequence[Contact]:
        result = await db.execute(
            select(Contact).where(Contact.person_id == person_id)
        )
        return result.scalars().all()


class AvitoAccountCRUD:
    @staticmethod
    async def get_available(db: AsyncSession) -> Optional[AvitoAccount]:
        result = await db.execute(
            select(AvitoAccount)
            .where(
                AvitoAccount.status == AccountStatus.ACTIVE,
                AvitoAccount.requests_today < 50
            )
            .order_by(AvitoAccount.requests_today.asc())
            .limit(1)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def mark_used(db: AsyncSession, account_id: int) -> None:
        await db.execute(
            update(AvitoAccount)
            .where(AvitoAccount.id == account_id)
            .values(
                last_used=datetime.utcnow(),
                requests_today=AvitoAccount.requests_today + 1
            )
        )
    
    @staticmethod
    async def mark_blocked(db: AsyncSession, account_id: int) -> None:
        await db.execute(
            update(AvitoAccount)
            .where(AvitoAccount.id == account_id)
            .values(status=AccountStatus.BLOCKED)
        )
    
    @staticmethod
    async def reset_daily_counters(db: AsyncSession) -> None:
        await db.execute(
            update(AvitoAccount).values(requests_today=0)
        )
    
    @staticmethod
    async def get_stats(db: AsyncSession) -> dict:
        total = await db.execute(select(func.count(AvitoAccount.id)))
        active = await db.execute(
            select(func.count(AvitoAccount.id)).where(AvitoAccount.status == AccountStatus.ACTIVE)
        )
        blocked = await db.execute(
            select(func.count(AvitoAccount.id)).where(AvitoAccount.status == AccountStatus.BLOCKED)
        )
        return {
            'total': total.scalar(),
            'active': active.scalar(),
            'blocked': blocked.scalar(),
        }


class ApiUsageCRUD:
    @staticmethod
    async def increment(db: AsyncSession, api_name: str, cost: int = 0) -> None:
        today = date.today()
        result = await db.execute(
            select(ApiUsage).where(ApiUsage.api_name == api_name, ApiUsage.date == today)
        )
        usage = result.scalar_one_or_none()
        
        if usage:
            await db.execute(
                update(ApiUsage)
                .where(ApiUsage.id == usage.id)
                .values(
                    requests_count=ApiUsage.requests_count + 1,
                    cost=ApiUsage.cost + cost if usage.cost else cost
                )
            )
        else:
            db.add(ApiUsage(api_name=api_name, date=today, requests_count=1, cost=cost))
    
    @staticmethod
    async def get_today_usage(db: AsyncSession, api_name: str) -> int:
        today = date.today()
        result = await db.execute(
            select(ApiUsage.requests_count).where(ApiUsage.api_name == api_name, ApiUsage.date == today)
        )
        return result.scalar() or 0
