from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    String, Integer, BigInteger, Text, DateTime, Date, Boolean, 
    ForeignKey, Enum as SQLEnum, Index, UniqueConstraint
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
import enum


class Base(DeclarativeBase):
    pass


class LeadStatus(enum.Enum):
    NEW = 'new'
    IDENTIFIED = 'identified'
    ENRICHED = 'enriched'
    CONTACT_FOUND = 'contact_found'
    EXPORTED = 'exported'
    FAILED = 'failed'
    DUPLICATE = 'duplicate'


class LeadSource(enum.Enum):
    HH = 'hh.ru'
    AVITO = 'avito.ru'
    YANDEX_MAPS = 'yandex.maps'
    TWOGIS = '2gis'


class AccountStatus(enum.Enum):
    ACTIVE = 'active'
    BLOCKED = 'blocked'
    COOLDOWN = 'cooldown'
    INVALID = 'invalid'
    PENDING = 'pending'


class Company(Base):
    __tablename__ = 'companies'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    inn: Mapped[str] = mapped_column(String(12), unique=True, nullable=False, index=True)
    ogrn: Mapped[Optional[str]] = mapped_column(String(15))
    name: Mapped[Optional[str]] = mapped_column(String(500))
    short_name: Mapped[Optional[str]] = mapped_column(String(255))
    legal_address: Mapped[Optional[str]] = mapped_column(Text)
    revenue: Mapped[Optional[int]] = mapped_column(BigInteger)  # in kopecks
    employee_count: Mapped[Optional[int]] = mapped_column(Integer)
    okved_main: Mapped[Optional[str]] = mapped_column(String(10))
    registration_date: Mapped[Optional[datetime]] = mapped_column(Date)
    status: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    leads: Mapped[List['Lead']] = relationship(back_populates='company')
    persons: Mapped[List['Person']] = relationship(back_populates='company')


class Lead(Base):
    __tablename__ = 'leads'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[LeadSource] = mapped_column(SQLEnum(LeadSource), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_id: Mapped[Optional[str]] = mapped_column(String(100))
    raw_company_name: Mapped[Optional[str]] = mapped_column(String(500))
    raw_phone: Mapped[Optional[str]] = mapped_column(String(50))
    raw_address: Mapped[Optional[str]] = mapped_column(Text)
    raw_description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[LeadStatus] = mapped_column(SQLEnum(LeadStatus), default=LeadStatus.NEW, index=True)
    company_id: Mapped[Optional[int]] = mapped_column(ForeignKey('companies.id'))
    matching_score: Mapped[Optional[int]] = mapped_column(Integer)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    company: Mapped[Optional['Company']] = relationship(back_populates='leads')
    
    __table_args__ = (
        UniqueConstraint('source', 'source_id', name='uq_lead_source'),
        Index('idx_leads_status', 'status'),
        Index('idx_leads_source', 'source'),
    )


class Person(Base):
    __tablename__ = 'persons'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), nullable=False)
    inn_personal: Mapped[Optional[str]] = mapped_column(String(12), index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    position: Mapped[Optional[str]] = mapped_column(String(255))
    is_director: Mapped[bool] = mapped_column(Boolean, default=False)
    is_founder: Mapped[bool] = mapped_column(Boolean, default=False)
    share_percent: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    company: Mapped['Company'] = relationship(back_populates='persons')
    contacts: Mapped[List['Contact']] = relationship(back_populates='person')
    
    __table_args__ = (
        Index('idx_persons_inn', 'inn_personal'),
    )


class Contact(Base):
    __tablename__ = 'contacts'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey('persons.id'), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    source: Mapped[Optional[str]] = mapped_column(String(50))  # vektor, manual, etc.
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    person: Mapped['Person'] = relationship(back_populates='contacts')
    
    __table_args__ = (
        UniqueConstraint('person_id', 'phone', name='uq_contact_phone'),
        Index('idx_contacts_phone', 'phone'),
    )


class AvitoAccount(Base):
    __tablename__ = 'avito_accounts'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    cookies: Mapped[Optional[str]] = mapped_column(Text)  # JSON
    status: Mapped[AccountStatus] = mapped_column(SQLEnum(AccountStatus), default=AccountStatus.PENDING)
    last_used: Mapped[Optional[datetime]] = mapped_column(DateTime)
    requests_today: Mapped[int] = mapped_column(Integer, default=0)
    blocked_until: Mapped[Optional[datetime]] = mapped_column(DateTime)
    proxy_id: Mapped[Optional[int]] = mapped_column(ForeignKey('proxy_servers.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    proxy: Mapped[Optional['ProxyServer']] = relationship(back_populates='accounts')


class ProxyServer(Base):
    __tablename__ = 'proxy_servers'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    server: Mapped[str] = mapped_column(String(500), nullable=False)
    proxy_type: Mapped[str] = mapped_column(String(50))  # residential, mobile, datacenter
    country: Mapped[Optional[str]] = mapped_column(String(10))
    rotate_url: Mapped[Optional[str]] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_check: Mapped[Optional[datetime]] = mapped_column(DateTime)
    fail_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    accounts: Mapped[List['AvitoAccount']] = relationship(back_populates='proxy')


class ApiUsage(Base):
    __tablename__ = 'api_usage'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    api_name: Mapped[str] = mapped_column(String(50), nullable=False)
    date: Mapped[datetime] = mapped_column(Date, nullable=False)
    requests_count: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[Optional[int]] = mapped_column(Integer)  # in kopecks
    
    __table_args__ = (
        UniqueConstraint('api_name', 'date', name='uq_api_usage_date'),
    )
