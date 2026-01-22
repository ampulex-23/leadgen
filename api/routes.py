from fastapi import APIRouter, HTTPException, Query, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
import yaml
from pathlib import Path

from leadgen.core.database import get_session
from leadgen.core.database.models import Lead, LeadSource, LeadStatus
from leadgen.config.logging import get_logger

log = get_logger(__name__)

router = APIRouter(prefix='/api')
security = HTTPBearer()

VALID_EMAIL = 'frwalkr@gmail.com'
VALID_PASSWORD = 'admin123'


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    token: str
    email: str


class LeadResponse(BaseModel):
    id: int
    source: str
    source_id: str
    source_url: Optional[str]
    raw_company_name: Optional[str]
    raw_phone: Optional[str]
    raw_address: Optional[str]
    raw_description: Optional[str]
    status: str
    matching_score: Optional[int]
    created_at: datetime
    processed_at: Optional[datetime]

    class Config:
        from_attributes = True


class LeadsListResponse(BaseModel):
    items: List[LeadResponse]
    total: int
    page: int
    per_page: int
    pages: int


class ScraperStatus(BaseModel):
    name: str
    display_name: str
    is_running: bool
    last_run: Optional[datetime]
    leads_count: int
    errors_count: int


class SourcesConfig(BaseModel):
    sources: dict
    revenue_threshold: int


class OrganizationResponse(BaseModel):
    name: str
    leads_count: int
    sources: List[str]
    first_seen: datetime
    last_seen: datetime
    sample_phone: Optional[str]
    sample_address: Optional[str]
    inn: Optional[str] = None
    kpp: Optional[str] = None
    ogrn: Optional[str] = None
    legal_name: Optional[str] = None
    legal_name_full: Optional[str] = None
    opf: Optional[str] = None
    legal_address: Optional[str] = None
    address_region: Optional[str] = None
    revenue: Optional[int] = None
    expense: Optional[int] = None
    employee_count: Optional[int] = None
    okved: Optional[str] = None
    okved_name: Optional[str] = None
    status: Optional[str] = None
    registration_date: Optional[str] = None
    is_identified: bool = False
    director_name: Optional[str] = None
    director_position: Optional[str] = None
    director_inn: Optional[str] = None
    director_phone: Optional[str] = None
    founders: Optional[List[dict]] = None
    taxes: Optional[List[dict]] = None
    activities: Optional[List[dict]] = None
    capital_sum: Optional[int] = None
    capital_type: Optional[str] = None
    phones: Optional[List[str]] = None
    emails: Optional[List[str]] = None
    websites: Optional[List[str]] = None
    tax_system: Optional[str] = None
    entity_type: Optional[str] = None

    class Config:
        from_attributes = True


class IdentifyRequest(BaseModel):
    company_name: str


class FounderInfo(BaseModel):
    name: Optional[str] = None
    inn: Optional[str] = None
    share: Optional[float] = None
    sum_uk: Optional[float] = None
    type: Optional[str] = None


class TaxInfo(BaseModel):
    name: Optional[str] = None
    paid: Optional[float] = None
    debt: Optional[float] = None


class ActivityInfo(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    main: Optional[bool] = None


class IdentifyResponse(BaseModel):
    success: bool
    inn: Optional[str] = None
    kpp: Optional[str] = None
    ogrn: Optional[str] = None
    legal_name: Optional[str] = None
    legal_name_full: Optional[str] = None
    opf: Optional[str] = None
    legal_address: Optional[str] = None
    address_region: Optional[str] = None
    revenue: Optional[int] = None
    expense: Optional[int] = None
    employee_count: Optional[int] = None
    okved: Optional[str] = None
    okved_name: Optional[str] = None
    status: Optional[str] = None
    registration_date: Optional[str] = None
    director_name: Optional[str] = None
    director_position: Optional[str] = None
    director_inn: Optional[str] = None
    director_phone: Optional[str] = None
    founders: Optional[List[FounderInfo]] = None
    taxes: Optional[List[TaxInfo]] = None
    activities: Optional[List[ActivityInfo]] = None
    capital_sum: Optional[float] = None
    capital_type: Optional[str] = None
    phones: Optional[List[str]] = None
    emails: Optional[List[str]] = None
    websites: Optional[List[str]] = None
    tax_system: Optional[str] = None
    entity_type: Optional[str] = None
    error: Optional[str] = None


class DeanonRequest(BaseModel):
    company_name: str


class DeanonResponse(BaseModel):
    success: bool
    director_name: Optional[str] = None
    director_phone: Optional[str] = None
    error: Optional[str] = None


class TelegramSessionStatus(BaseModel):
    is_authorized: bool
    phone: Optional[str] = None
    username: Optional[str] = None
    first_name: Optional[str] = None


class TelegramAuthRequest(BaseModel):
    phone: str


class TelegramAuthResponse(BaseModel):
    success: bool
    phone_code_hash: Optional[str] = None
    error: Optional[str] = None


class TelegramCodeRequest(BaseModel):
    phone: str
    code: str
    phone_code_hash: str


class TelegramCodeResponse(BaseModel):
    success: bool
    username: Optional[str] = None
    first_name: Optional[str] = None
    error: Optional[str] = None


class VektorBalanceResponse(BaseModel):
    success: bool
    balance: Optional[float] = None
    raw_response: Optional[str] = None
    error: Optional[str] = None


class VektorConfigRequest(BaseModel):
    bot_username: Optional[str] = None
    api_token: Optional[str] = None


class VektorConfigResponse(BaseModel):
    bot_username: str
    api_token_set: bool


class OrganizationsListResponse(BaseModel):
    items: List[OrganizationResponse]
    total: int
    page: int
    per_page: int
    pages: int


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    if not token:
        raise HTTPException(status_code=401, detail='Invalid token')
    return token


@router.post('/auth/login', response_model=LoginResponse)
async def login(request: LoginRequest):
    if request.email == VALID_EMAIL and request.password == VALID_PASSWORD:
        import base64
        token = base64.b64encode(f'{request.email}:{datetime.now().timestamp()}'.encode()).decode()
        return LoginResponse(token=token, email=request.email)
    raise HTTPException(status_code=401, detail='Invalid credentials')


@router.get('/leads', response_model=LeadsListResponse)
async def get_leads(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    source: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    _: str = Depends(verify_token),
):
    async with get_session() as session:
        from sqlalchemy import select, func
        from leadgen.core.database.models import Lead
        
        query = select(Lead)
        count_query = select(func.count(Lead.id))
        
        if source:
            try:
                source_enum = LeadSource(source)
                query = query.where(Lead.source == source_enum)
                count_query = count_query.where(Lead.source == source_enum)
            except ValueError:
                pass
        
        if status:
            try:
                status_enum = LeadStatus(status)
                query = query.where(Lead.status == status_enum)
                count_query = count_query.where(Lead.status == status_enum)
            except ValueError:
                pass
        
        if search:
            from sqlalchemy import or_
            search_filter = or_(
                Lead.raw_company_name.ilike(f'%{search}%'),
                Lead.raw_description.ilike(f'%{search}%'),
            )
            query = query.where(search_filter)
            count_query = count_query.where(search_filter)
        
        total_result = await session.execute(count_query)
        total = total_result.scalar() or 0
        
        query = query.order_by(Lead.id.desc())
        query = query.offset((page - 1) * per_page).limit(per_page)
        
        result = await session.execute(query)
        leads = result.scalars().all()
        
        pages = (total + per_page - 1) // per_page
        
        return LeadsListResponse(
            items=[
                LeadResponse(
                    id=lead.id,
                    source=lead.source.value if lead.source else 'UNKNOWN',
                    source_id=lead.source_id or '',
                    source_url=lead.source_url,
                    raw_company_name=lead.raw_company_name,
                    raw_phone=lead.raw_phone,
                    raw_address=lead.raw_address,
                    raw_description=lead.raw_description,
                    status=lead.status.value if lead.status else 'NEW',
                    matching_score=lead.matching_score,
                    created_at=lead.created_at or datetime.now(),
                    processed_at=lead.processed_at,
                )
                for lead in leads
            ],
            total=total,
            page=page,
            per_page=per_page,
            pages=pages,
        )


@router.get('/leads/{lead_id}', response_model=LeadResponse)
async def get_lead(lead_id: int, _: str = Depends(verify_token)):
    async with get_session() as session:
        from sqlalchemy import select
        result = await session.execute(select(Lead).where(Lead.id == lead_id))
        lead = result.scalar()
        if not lead:
            raise HTTPException(status_code=404, detail='Lead not found')
        return LeadResponse(
            id=lead.id,
            source=lead.source.value if lead.source else 'UNKNOWN',
            source_id=lead.source_id or '',
            source_url=lead.source_url,
            raw_company_name=lead.raw_company_name,
            raw_phone=lead.raw_phone,
            raw_address=lead.raw_address,
            raw_description=lead.raw_description,
            status=lead.status.value if lead.status else 'NEW',
            matching_score=lead.matching_score,
            created_at=lead.created_at or datetime.now(),
            processed_at=lead.processed_at,
        )


@router.get('/scraper/status', response_model=List[ScraperStatus])
async def get_scraper_status(_: str = Depends(verify_token)):
    scrapers = [
        ScraperStatus(
            name='hh',
            display_name='HeadHunter',
            is_running=False,
            last_run=None,
            leads_count=0,
            errors_count=0,
        ),
        ScraperStatus(
            name='avito',
            display_name='Avito',
            is_running=False,
            last_run=None,
            leads_count=0,
            errors_count=0,
        ),
        ScraperStatus(
            name='yandex_maps',
            display_name='Яндекс.Карты',
            is_running=False,
            last_run=None,
            leads_count=0,
            errors_count=0,
        ),
        ScraperStatus(
            name='twogis',
            display_name='2ГИС',
            is_running=False,
            last_run=None,
            leads_count=0,
            errors_count=0,
        ),
    ]
    
    async with get_session() as session:
        from sqlalchemy import select, func
        from leadgen.core.database.models import Lead, LeadSource
        
        for scraper in scrapers:
            source_map = {
                'hh': LeadSource.HH,
                'avito': LeadSource.AVITO,
                'yandex_maps': LeadSource.YANDEX_MAPS,
                'twogis': LeadSource.TWOGIS,
            }
            
            if scraper.name in source_map:
                source = source_map[scraper.name]
                
                count_result = await session.execute(
                    select(func.count(Lead.id)).where(Lead.source == source)
                )
                scraper.leads_count = count_result.scalar() or 0
                
                last_result = await session.execute(
                    select(Lead.created_at)
                    .where(Lead.source == source)
                    .order_by(Lead.created_at.desc())
                    .limit(1)
                )
                last_lead = last_result.scalar()
                if last_lead:
                    scraper.last_run = last_lead
    
    return scrapers


@router.post('/scraper/start/{source}')
async def start_scraper(source: str, _: str = Depends(verify_token)):
    from leadgen.core.queue.celery_app import celery_app
    
    task_map = {
        'hh': 'leadgen.core.queue.tasks.scrape_hh',
        'avito': 'leadgen.core.queue.tasks.scrape_avito',
        'yandex_maps': 'leadgen.core.queue.tasks.scrape_yandex_maps',
        'twogis': 'leadgen.core.queue.tasks.scrape_twogis',
    }
    
    if source not in task_map:
        raise HTTPException(status_code=400, detail=f'Unknown source: {source}')
    
    try:
        celery_app.send_task(task_map[source])
        return {'status': 'started', 'source': source}
    except Exception as e:
        log.error('Failed to start scraper', source=source, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post('/scraper/stop/{source}')
async def stop_scraper(source: str, _: str = Depends(verify_token)):
    return {'status': 'stopped', 'source': source, 'message': 'Stop not implemented yet'}


@router.get('/config/sources', response_model=SourcesConfig)
async def get_sources_config(_: str = Depends(verify_token)):
    config_path = Path(__file__).parent.parent / 'filters' / 'sources.yaml'
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        return SourcesConfig(
            sources=config.get('sources', {}),
            revenue_threshold=config.get('revenue_threshold', 240000000),
        )
    except Exception as e:
        log.error('Failed to load sources config', error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put('/config/sources')
async def update_sources_config(config: SourcesConfig, _: str = Depends(verify_token)):
    config_path = Path(__file__).parent.parent / 'filters' / 'sources.yaml'
    
    try:
        data = {
            'sources': config.sources,
            'revenue_threshold': config.revenue_threshold,
        }
        
        with open(config_path, 'w', encoding='utf-8') as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
        
        return {'status': 'updated'}
    except Exception as e:
        log.error('Failed to update sources config', error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


class AISearchRequest(BaseModel):
    query: str


class AISearchResponse(BaseModel):
    matching_names: List[str]


@router.post('/organizations/ai-search', response_model=AISearchResponse)
async def ai_search_organizations(
    request: AISearchRequest,
    _: str = Depends(verify_token),
):
    """AI-powered search across all organization data."""
    import json
    import httpx
    from leadgen.config import settings
    
    log.info('AI search started', query=request.query)
    
    async with get_session() as session:
        from sqlalchemy import select
        from leadgen.core.database.models import CompanyIdentification
        
        # Get all enriched companies with their data
        result = await session.execute(
            select(CompanyIdentification).where(CompanyIdentification.inn.isnot(None))
        )
        companies = result.scalars().all()
        
        log.info('AI search: found companies', count=len(companies))
        
        if not companies:
            return AISearchResponse(matching_names=[])
        
        # Build search context for AI
        company_data = []
        for c in companies:
            founders = json.loads(c.founders_json) if c.founders_json else []
            activities = json.loads(c.activities_json) if c.activities_json else []
            
            company_data.append({
                'raw_name': c.raw_name,
                'legal_name': c.legal_name,
                'inn': c.inn,
                'okved': c.okved,
                'okved_name': c.okved_name,
                'activities': [a.get('name') for a in activities if a.get('name')],
                'director': c.director_name,
                'founders': [f.get('name') for f in founders if f.get('name')],
                'address': c.legal_address,
                'status': c.status,
                'revenue': c.revenue,
                'employee_count': c.employee_count,
            })
        
        prompt = f'''Найди компании, соответствующие запросу: "{request.query}"

Данные компаний (JSON):
{json.dumps(company_data, ensure_ascii=False, indent=2)}

Верни JSON массив с полем "matches" содержащим raw_name компаний, которые соответствуют запросу.
Учитывай все данные: название, вид деятельности, директора, учредителей, адрес, статус.
Если запрос про "IT компании" - ищи по ОКВЭД 62.*, 63.* и т.д.
Если запрос про конкретного человека - ищи в директорах и учредителях.
Если запрос про регион - ищи в адресах.

Пример ответа: {{"matches": ["Компания 1", "Компания 2"]}}
Если ничего не найдено: {{"matches": []}}'''

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    'https://api.openai.com/v1/chat/completions',
                    headers={
                        'Authorization': f'Bearer {settings.openai_api_key}',
                        'Content-Type': 'application/json',
                    },
                    json={
                        'model': 'gpt-4o-mini',
                        'messages': [{'role': 'user', 'content': prompt}],
                        'temperature': 0,
                        'response_format': {'type': 'json_object'},
                    }
                )
                
                log.info('AI search: OpenAI response', status=response.status_code)
                
                if response.status_code != 200:
                    log.error('AI search: OpenAI error', status=response.status_code, body=response.text[:500])
                    return AISearchResponse(matching_names=[])
                
                data = response.json()
                result_text = data['choices'][0]['message']['content']
                result_json = json.loads(result_text)
                matches = result_json.get('matches', [])
                
                log.info('AI search completed', query=request.query, matches_count=len(matches))
                return AISearchResponse(matching_names=matches)
        except Exception as e:
            log.error('AI search failed', query=request.query, error=str(e))
            import traceback
            log.error('AI search traceback', tb=traceback.format_exc())
            return AISearchResponse(matching_names=[])


@router.get('/organizations', response_model=OrganizationsListResponse)
async def get_organizations(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    search: Optional[str] = None,
    names: Optional[str] = None,
    filter_type: Optional[str] = Query(None, description='all, enriched, deanon'),
    _: str = Depends(verify_token),
):
    import json
    async with get_session() as session:
        from sqlalchemy import select, func, distinct
        from leadgen.core.database.models import Lead, CompanyIdentification
        
        # Get filtered company names first if filter is applied
        filter_names = None
        if filter_type == 'enriched':
            ident_q = select(CompanyIdentification.raw_name).where(
                CompanyIdentification.raw_name.isnot(None)
            )
            result = await session.execute(ident_q)
            filter_names = [r[0] for r in result.all()]
        elif filter_type == 'deanon':
            ident_q = select(CompanyIdentification.raw_name).where(
                CompanyIdentification.raw_name.isnot(None),
                CompanyIdentification.director_phone.isnot(None)
            )
            result = await session.execute(ident_q)
            filter_names = [r[0] for r in result.all()]
        
        # Return empty if filter applied but no matches
        if filter_names is not None and len(filter_names) == 0:
            return OrganizationsListResponse(items=[], total=0, page=page, per_page=per_page, pages=0)
        
        base_query = select(
            Lead.raw_company_name,
            func.count(Lead.id).label('leads_count'),
            func.array_agg(distinct(Lead.source)).label('sources'),
            func.min(Lead.created_at).label('first_seen'),
            func.max(Lead.created_at).label('last_seen'),
            func.max(Lead.raw_phone).label('sample_phone'),
            func.max(Lead.raw_address).label('sample_address'),
        ).where(Lead.raw_company_name.isnot(None))
        
        # Apply enriched/deanon filter
        if filter_names is not None:
            base_query = base_query.where(Lead.raw_company_name.in_(filter_names))
        
        # Filter by specific names (from AI search)
        if names:
            name_list = names.split('|||')
            base_query = base_query.where(Lead.raw_company_name.in_(name_list))
        elif search:
            base_query = base_query.where(Lead.raw_company_name.ilike(f'%{search}%'))
        
        base_query = base_query.group_by(Lead.raw_company_name)
        
        count_subquery = select(func.count(distinct(Lead.raw_company_name))).where(Lead.raw_company_name.isnot(None))
        if filter_names is not None:
            count_subquery = count_subquery.where(Lead.raw_company_name.in_(filter_names))
        if search:
            count_subquery = count_subquery.where(Lead.raw_company_name.ilike(f'%{search}%'))
        
        total_result = await session.execute(count_subquery)
        total = total_result.scalar() or 0
        
        query = base_query.order_by(func.count(Lead.id).desc()).offset((page - 1) * per_page).limit(per_page)
        result = await session.execute(query)
        rows = result.all()
        
        pages = (total + per_page - 1) // per_page
        
        company_names = [row.raw_company_name for row in rows]
        ident_query = select(CompanyIdentification).where(CompanyIdentification.raw_name.in_(company_names))
        ident_result = await session.execute(ident_query)
        identifications = {i.raw_name: i for i in ident_result.scalars().all()}
        
        items = []
        for row in rows:
            ident = identifications.get(row.raw_company_name)
            items.append(OrganizationResponse(
                name=row.raw_company_name,
                leads_count=row.leads_count,
                sources=[s.value if hasattr(s, 'value') else str(s) for s in (row.sources or [])],
                first_seen=row.first_seen,
                last_seen=row.last_seen,
                sample_phone=row.sample_phone,
                sample_address=row.sample_address,
                inn=ident.inn if ident else None,
                kpp=ident.kpp if ident else None,
                ogrn=ident.ogrn if ident else None,
                legal_name=ident.legal_name if ident else None,
                legal_name_full=ident.legal_name_full if ident else None,
                opf=ident.opf if ident else None,
                legal_address=ident.legal_address if ident else None,
                address_region=getattr(ident, 'address_region', None) if ident else None,
                revenue=ident.revenue if ident else None,
                expense=ident.expense if ident else None,
                employee_count=ident.employee_count if ident else None,
                okved=ident.okved if ident else None,
                okved_name=ident.okved_name if ident else None,
                status=ident.status if ident else None,
                registration_date=ident.registration_date if ident else None,
                is_identified=ident is not None,
                director_name=ident.director_name if ident else None,
                director_position=ident.director_position if ident else None,
                director_inn=getattr(ident, 'director_inn', None) if ident else None,
                director_phone=ident.director_phone if ident else None,
                founders=json.loads(ident.founders_json) if ident and ident.founders_json else None,
                taxes=json.loads(getattr(ident, 'taxes_json', None) or '[]') if ident and getattr(ident, 'taxes_json', None) else None,
                activities=json.loads(getattr(ident, 'activities_json', None) or '[]') if ident and getattr(ident, 'activities_json', None) else None,
                capital_sum=getattr(ident, 'capital_sum', None) if ident else None,
                capital_type=getattr(ident, 'capital_type', None) if ident else None,
                phones=json.loads(getattr(ident, 'phones_json', None) or '[]') if ident and getattr(ident, 'phones_json', None) else None,
                emails=json.loads(getattr(ident, 'emails_json', None) or '[]') if ident and getattr(ident, 'emails_json', None) else None,
                websites=json.loads(getattr(ident, 'websites_json', None) or '[]') if ident and getattr(ident, 'websites_json', None) else None,
                tax_system=getattr(ident, 'tax_system', None) if ident else None,
                entity_type=getattr(ident, 'entity_type', None) if ident else None,
            ))
        
        return OrganizationsListResponse(
            items=items,
            total=total,
            page=page,
            per_page=per_page,
            pages=pages,
        )


@router.post('/organizations/identify', response_model=IdentifyResponse)
async def identify_organization(
    request: IdentifyRequest,
    _: str = Depends(verify_token),
):
    from leadgen.enrichment.fns_client import FNSClient
    from leadgen.enrichment.ai_normalizer import AICompanyNormalizer
    from leadgen.core.database.models import CompanyIdentification
    
    async with get_session() as session:
        from sqlalchemy import select
        
        existing = await session.execute(
            select(CompanyIdentification).where(CompanyIdentification.raw_name == request.company_name)
        )
        if existing.scalar_one_or_none():
            return IdentifyResponse(success=False, error='Организация уже идентифицирована')
        
        client = FNSClient()
        ai_normalizer = AICompanyNormalizer()
        
        try:
            data = await client.identify_company(request.company_name)
            
            if not data:
                log.info('FNS not found, trying AI normalization', company=request.company_name)
                variants = await ai_normalizer.suggest_search_variants(request.company_name)
                
                for variant in variants:
                    data = await client.identify_company(variant)
                    if data:
                        log.info('Found via AI variant', original=request.company_name, variant=variant)
                        break
            
            if not data:
                return IdentifyResponse(success=False, error='Организация не найдена в ФНС')
            
            import json
            founders = data.get('founders') or []
            taxes = data.get('taxes') or []
            activities = data.get('activities') or []
            phones = data.get('phones') or []
            emails = data.get('emails') or []
            websites = data.get('websites') or []
            
            identification = CompanyIdentification(
                raw_name=request.company_name,
                inn=data.get('inn'),
                kpp=data.get('kpp'),
                ogrn=data.get('ogrn'),
                legal_name=data.get('name_short') or data.get('name_full'),
                legal_name_full=data.get('name_full'),
                opf=data.get('okopf'),
                legal_address=data.get('address'),
                address_region=data.get('address_region'),
                revenue=int(data.get('income')) if data.get('income') else None,
                expense=int(data.get('expense')) if data.get('expense') else None,
                employee_count=data.get('employee_count'),
                okved=data.get('okved'),
                okved_name=data.get('okved_name'),
                status=data.get('status'),
                registration_date=data.get('registration_date'),
                director_name=data.get('director_name'),
                director_position=data.get('director_position'),
                director_inn=data.get('director_inn'),
                founders_json=json.dumps(founders, ensure_ascii=False) if founders else None,
                capital_sum=int(data.get('capital_sum')) if data.get('capital_sum') else None,
                capital_type=data.get('capital_type'),
                taxes_json=json.dumps(taxes, ensure_ascii=False) if taxes else None,
                activities_json=json.dumps(activities, ensure_ascii=False) if activities else None,
                phones_json=json.dumps(phones, ensure_ascii=False) if phones else None,
                emails_json=json.dumps(emails, ensure_ascii=False) if emails else None,
                websites_json=json.dumps(websites, ensure_ascii=False) if websites else None,
                tax_system=data.get('tax_system'),
                entity_type=data.get('entity_type'),
            )
            session.add(identification)
            await session.commit()
            
            return IdentifyResponse(
                success=True,
                inn=identification.inn,
                kpp=identification.kpp,
                ogrn=identification.ogrn,
                legal_name=identification.legal_name,
                legal_name_full=identification.legal_name_full,
                opf=identification.opf,
                legal_address=identification.legal_address,
                address_region=identification.address_region,
                revenue=identification.revenue,
                expense=identification.expense,
                employee_count=identification.employee_count,
                okved=identification.okved,
                okved_name=identification.okved_name,
                status=identification.status,
                registration_date=identification.registration_date,
                director_name=identification.director_name,
                director_position=identification.director_position,
                director_inn=identification.director_inn,
                founders=founders,
                taxes=taxes,
                activities=activities,
                capital_sum=identification.capital_sum,
                capital_type=identification.capital_type,
                phones=phones,
                emails=emails,
                websites=websites,
                tax_system=identification.tax_system,
                entity_type=identification.entity_type,
            )
        except Exception as e:
            log.error('Identification failed', company=request.company_name, error=str(e))
            return IdentifyResponse(success=False, error=str(e))
        finally:
            await client.close()
            await ai_normalizer.close()


class PersonEnrichRequest(BaseModel):
    inn: str


class RelatedCompany(BaseModel):
    inn: Optional[str] = None
    ogrn: Optional[str] = None
    name: Optional[str] = None
    status: Optional[str] = None
    address: Optional[str] = None
    activity: Optional[str] = None
    role: Optional[str] = None
    type: Optional[str] = None


class PersonEnrichResponse(BaseModel):
    success: bool
    inn: Optional[str] = None
    full_name: Optional[str] = None
    ogrnip: Optional[str] = None
    ip_status: Optional[str] = None
    ip_registration_date: Optional[str] = None
    ip_termination_date: Optional[str] = None
    ip_address: Optional[str] = None
    ip_okved: Optional[str] = None
    ip_okved_name: Optional[str] = None
    email: Optional[str] = None
    related_companies: Optional[List[RelatedCompany]] = None
    error: Optional[str] = None


@router.post('/persons/enrich', response_model=PersonEnrichResponse)
async def enrich_person(
    request: PersonEnrichRequest,
    _: str = Depends(verify_token),
):
    """Обогатить данные физлица по ИНН."""
    from leadgen.enrichment.fns_client import FNSClient
    from leadgen.core.database.models import PersonIdentification
    
    async with get_session() as session:
        from sqlalchemy import select
        
        # Check if already enriched
        result = await session.execute(
            select(PersonIdentification).where(PersonIdentification.inn == request.inn)
        )
        existing = result.scalar_one_or_none()
        
        if existing:
            # Return existing data
            import json
            related = json.loads(existing.related_companies_json) if existing.related_companies_json else []
            return PersonEnrichResponse(
                success=True,
                inn=existing.inn,
                full_name=existing.full_name,
                ogrnip=existing.ogrnip,
                ip_status=existing.ip_status,
                ip_registration_date=existing.ip_registration_date,
                ip_termination_date=existing.ip_termination_date,
                ip_address=existing.ip_address,
                ip_okved=existing.ip_okved,
                ip_okved_name=existing.ip_okved_name,
                email=existing.email,
                related_companies=related,
            )
        
        client = FNSClient()
        
        try:
            raw_data = await client.get_person_by_inn(request.inn)
            if not raw_data:
                return PersonEnrichResponse(success=False, error='Данные не найдены в ФНС')
            
            parsed = client.parse_person_data(raw_data)
            
            import json
            related_companies = parsed.get('related_companies') or []
            
            # Save to DB
            person = PersonIdentification(
                inn=request.inn,
                full_name=parsed.get('full_name'),
                ogrnip=parsed.get('ogrnip'),
                ip_status=parsed.get('ip_status'),
                ip_registration_date=parsed.get('ip_registration_date'),
                ip_termination_date=parsed.get('ip_termination_date'),
                ip_address=parsed.get('ip_address'),
                ip_okved=parsed.get('ip_okved'),
                ip_okved_name=parsed.get('ip_okved_name'),
                email=parsed.get('email'),
                related_companies_json=json.dumps(related_companies, ensure_ascii=False) if related_companies else None,
            )
            session.add(person)
            await session.commit()
            
            log.info('Person enriched', inn=request.inn, name=parsed.get('full_name'))
            
            return PersonEnrichResponse(
                success=True,
                inn=request.inn,
                full_name=parsed.get('full_name'),
                ogrnip=parsed.get('ogrnip'),
                ip_status=parsed.get('ip_status'),
                ip_registration_date=parsed.get('ip_registration_date'),
                ip_termination_date=parsed.get('ip_termination_date'),
                ip_address=parsed.get('ip_address'),
                ip_okved=parsed.get('ip_okved'),
                ip_okved_name=parsed.get('ip_okved_name'),
                email=parsed.get('email'),
                related_companies=related_companies,
            )
        except Exception as e:
            log.error('Person enrichment failed', inn=request.inn, error=str(e))
            return PersonEnrichResponse(success=False, error=str(e))
        finally:
            await client.close()


@router.get('/persons/{inn}', response_model=PersonEnrichResponse)
async def get_person(
    inn: str,
    _: str = Depends(verify_token),
):
    """Получить данные физлица по ИНН."""
    from leadgen.core.database.models import PersonIdentification
    
    async with get_session() as session:
        from sqlalchemy import select
        
        result = await session.execute(
            select(PersonIdentification).where(PersonIdentification.inn == inn)
        )
        person = result.scalar_one_or_none()
        
        if not person:
            return PersonEnrichResponse(success=False, error='Физлицо не найдено')
        
        import json
        related = json.loads(person.related_companies_json) if person.related_companies_json else []
        
        return PersonEnrichResponse(
            success=True,
            inn=person.inn,
            full_name=person.full_name,
            ogrnip=person.ogrnip,
            ip_status=person.ip_status,
            ip_registration_date=person.ip_registration_date,
            ip_termination_date=person.ip_termination_date,
            ip_address=person.ip_address,
            ip_okved=person.ip_okved,
            ip_okved_name=person.ip_okved_name,
            email=person.email,
            related_companies=related,
        )


@router.post('/organizations/reenrich', response_model=IdentifyResponse)
async def reenrich_organization(
    request: IdentifyRequest,
    _: str = Depends(verify_token),
):
    """Переобогатить компанию данными из ФНС (обновить существующую запись)."""
    from leadgen.enrichment.fns_client import FNSClient
    from leadgen.core.database.models import CompanyIdentification
    
    async with get_session() as session:
        from sqlalchemy import select
        
        result = await session.execute(
            select(CompanyIdentification).where(CompanyIdentification.raw_name == request.company_name)
        )
        identification = result.scalar_one_or_none()
        
        if not identification:
            return IdentifyResponse(success=False, error='Организация не найдена в базе')
        
        if not identification.inn:
            return IdentifyResponse(success=False, error='У организации нет ИНН для переобогащения')
        
        client = FNSClient()
        
        try:
            data = await client.get_company_by_inn(identification.inn)
            
            if not data:
                return IdentifyResponse(success=False, error='Организация не найдена в ФНС')
            
            parsed = client.parse_company_data(data)
            
            import json
            founders = parsed.get('founders') or []
            taxes = parsed.get('taxes') or []
            activities = parsed.get('activities') or []
            phones = parsed.get('phones') or []
            emails = parsed.get('emails') or []
            websites = parsed.get('websites') or []
            
            # Update all fields
            identification.kpp = parsed.get('kpp')
            identification.ogrn = parsed.get('ogrn')
            identification.legal_name = parsed.get('name_short') or parsed.get('name_full')
            identification.legal_name_full = parsed.get('name_full')
            identification.opf = parsed.get('okopf')
            identification.legal_address = parsed.get('address')
            identification.address_region = parsed.get('address_region')
            identification.revenue = int(parsed.get('income')) if parsed.get('income') else None
            identification.expense = int(parsed.get('expense')) if parsed.get('expense') else None
            identification.employee_count = parsed.get('employee_count')
            identification.okved = parsed.get('okved')
            identification.okved_name = parsed.get('okved_name')
            identification.status = parsed.get('status')
            identification.registration_date = parsed.get('registration_date')
            identification.director_name = parsed.get('director_name')
            identification.director_position = parsed.get('director_position')
            identification.director_inn = parsed.get('director_inn')
            identification.founders_json = json.dumps(founders, ensure_ascii=False) if founders else None
            identification.capital_sum = int(parsed.get('capital_sum')) if parsed.get('capital_sum') else None
            identification.capital_type = parsed.get('capital_type')
            identification.taxes_json = json.dumps(taxes, ensure_ascii=False) if taxes else None
            identification.activities_json = json.dumps(activities, ensure_ascii=False) if activities else None
            identification.phones_json = json.dumps(phones, ensure_ascii=False) if phones else None
            identification.emails_json = json.dumps(emails, ensure_ascii=False) if emails else None
            identification.websites_json = json.dumps(websites, ensure_ascii=False) if websites else None
            identification.tax_system = parsed.get('tax_system')
            identification.entity_type = parsed.get('entity_type')
            
            await session.commit()
            
            log.info('Company re-enriched', company=request.company_name, inn=identification.inn)
            
            return IdentifyResponse(
                success=True,
                inn=identification.inn,
                kpp=identification.kpp,
                ogrn=identification.ogrn,
                legal_name=identification.legal_name,
                legal_name_full=identification.legal_name_full,
                opf=identification.opf,
                legal_address=identification.legal_address,
                address_region=identification.address_region,
                revenue=identification.revenue,
                expense=identification.expense,
                employee_count=identification.employee_count,
                okved=identification.okved,
                okved_name=identification.okved_name,
                status=identification.status,
                registration_date=identification.registration_date,
                director_name=identification.director_name,
                director_position=identification.director_position,
                director_inn=identification.director_inn,
                founders=founders,
                taxes=taxes,
                activities=activities,
                capital_sum=identification.capital_sum,
                capital_type=identification.capital_type,
                phones=phones,
                emails=emails,
                websites=websites,
                tax_system=identification.tax_system,
                entity_type=identification.entity_type,
            )
        except Exception as e:
            log.error('Re-enrichment failed', company=request.company_name, error=str(e))
            return IdentifyResponse(success=False, error=str(e))
        finally:
            await client.close()


class HHEnrichRequest(BaseModel):
    company_name: str


class HHEnrichResponse(BaseModel):
    success: bool
    industries: Optional[List[str]] = None
    site_url: Optional[str] = None
    error: Optional[str] = None


@router.post('/organizations/enrich-hh', response_model=HHEnrichResponse)
async def enrich_organization_hh(
    request: HHEnrichRequest,
    _: str = Depends(verify_token),
):
    """Обогатить компанию данными из HH API (отрасли, сайт)."""
    import json
    from leadgen.scrapers.hh_scraper import HHScraper
    from leadgen.core.database.models import CompanyIdentification, Lead
    
    async with get_session() as session:
        from sqlalchemy import select
        
        # Find company identification
        result = await session.execute(
            select(CompanyIdentification).where(CompanyIdentification.raw_name == request.company_name)
        )
        identification = result.scalar_one_or_none()
        
        if not identification:
            return HHEnrichResponse(success=False, error='Организация не найдена')
        
        # Check if already has HH data
        if identification.hh_industries_json:
            industries = json.loads(identification.hh_industries_json)
            return HHEnrichResponse(
                success=True,
                industries=industries,
                site_url=identification.hh_site_url,
            )
        
        # Try to find employer_id from leads
        lead_result = await session.execute(
            select(Lead).where(Lead.raw_company_name == request.company_name).limit(1)
        )
        lead = lead_result.scalar_one_or_none()
        
        employer_id = None
        if lead and lead.extra_data:
            try:
                extra = json.loads(lead.extra_data) if isinstance(lead.extra_data, str) else lead.extra_data
                employer_id = extra.get('hh_employer_id')
            except:
                pass
        
        if not employer_id:
            # Search HH API for this company
            scraper = HHScraper()
            try:
                response = await scraper.client.get('/employers', params={
                    'text': identification.legal_name or request.company_name,
                    'only_with_vacancies': 'false',
                })
                if response.status_code == 200:
                    data = response.json()
                    items = data.get('items', [])
                    if items:
                        employer_id = str(items[0].get('id'))
            except Exception as e:
                log.error('HH employer search failed', error=str(e))
            finally:
                await scraper.close()
        
        if not employer_id:
            return HHEnrichResponse(success=False, error='Работодатель не найден в HH')
        
        # Get employer details
        scraper = HHScraper()
        try:
            employer_data = await scraper.get_employer_details(employer_id)
            
            if not employer_data:
                return HHEnrichResponse(success=False, error='Не удалось получить данные работодателя')
            
            industries = [ind.get('name') for ind in employer_data.get('industries', [])]
            site_url = employer_data.get('site_url')
            
            # Save to database
            identification.hh_employer_id = employer_id
            identification.hh_industries_json = json.dumps(industries, ensure_ascii=False) if industries else None
            identification.hh_site_url = site_url
            
            await session.commit()
            
            log.info('HH enrichment completed', company=request.company_name, industries=industries)
            
            return HHEnrichResponse(
                success=True,
                industries=industries,
                site_url=site_url,
            )
        except Exception as e:
            log.error('HH enrichment failed', company=request.company_name, error=str(e))
            return HHEnrichResponse(success=False, error=str(e))
        finally:
            await scraper.close()


@router.post('/organizations/enrich-hh-all')
async def enrich_all_organizations_hh(
    _: str = Depends(verify_token),
):
    """Обогатить все компании данными из HH API (фоновая задача)."""
    import json
    import asyncio
    from leadgen.scrapers.hh_scraper import HHScraper
    from leadgen.core.database.models import CompanyIdentification
    
    async with get_session() as session:
        from sqlalchemy import select
        
        # Get all companies without HH data
        result = await session.execute(
            select(CompanyIdentification).where(
                CompanyIdentification.hh_industries_json.is_(None),
                CompanyIdentification.inn.isnot(None)
            )
        )
        companies = result.scalars().all()
        
        if not companies:
            return {'success': True, 'message': 'Все компании уже обогащены', 'count': 0}
        
        scraper = HHScraper()
        enriched_count = 0
        
        try:
            for company in companies:
                try:
                    # Search for employer
                    response = await scraper.client.get('/employers', params={
                        'text': company.legal_name or company.raw_name,
                        'only_with_vacancies': 'false',
                    })
                    
                    if response.status_code != 200:
                        continue
                    
                    data = response.json()
                    items = data.get('items', [])
                    
                    if not items:
                        continue
                    
                    employer_id = str(items[0].get('id'))
                    employer_data = await scraper.get_employer_details(employer_id)
                    
                    if not employer_data:
                        continue
                    
                    industries = [ind.get('name') for ind in employer_data.get('industries', [])]
                    site_url = employer_data.get('site_url')
                    
                    company.hh_employer_id = employer_id
                    company.hh_industries_json = json.dumps(industries, ensure_ascii=False) if industries else None
                    company.hh_site_url = site_url
                    
                    enriched_count += 1
                    log.info('HH enriched', company=company.raw_name, industries=industries)
                    
                    # Rate limiting
                    await asyncio.sleep(0.5)
                    
                except Exception as e:
                    log.error('HH enrichment error', company=company.raw_name, error=str(e))
                    continue
            
            await session.commit()
            
            return {
                'success': True,
                'message': f'Обогащено {enriched_count} из {len(companies)} компаний',
                'count': enriched_count,
            }
        finally:
            await scraper.close()


class DeanonResultsResponse(BaseModel):
    success: bool
    director_name: Optional[str] = None
    director_phone: Optional[str] = None
    deanon_results: Optional[dict] = None
    deanon_at: Optional[str] = None
    error: Optional[str] = None


@router.post('/organizations/deanon', response_model=DeanonResultsResponse)
async def deanon_organization(
    request: DeanonRequest,
    _: str = Depends(verify_token),
):
    """Пробив контактов ЛПР через VEKTOR Bot и Dyxless API."""
    import json
    from datetime import datetime
    from leadgen.deanon.vektor_client import VektorClient
    from leadgen.deanon.dyxless_client import DyxlessClient
    from leadgen.core.database.models import CompanyIdentification
    
    async with get_session() as session:
        from sqlalchemy import select
        
        result = await session.execute(
            select(CompanyIdentification).where(CompanyIdentification.raw_name == request.company_name)
        )
        identification = result.scalar_one_or_none()
        
        if not identification:
            return DeanonResultsResponse(success=False, error='Сначала обогатите данные компании через ФНС')
        
        if not identification.director_name:
            return DeanonResultsResponse(success=False, error='Директор не найден в данных ФНС')
        
        # Collect results from both services
        deanon_results = {
            'vektor': {'status': 'pending', 'data': []},
            'dyxless': {'status': 'pending', 'data': []},
        }
        found_phone = None
        found_by_inn = False  # Flag for INN match (highest priority)
        vektor_phone = None
        
        # 1. Search via Dyxless by FIO (priority - can match by INN)
        dyxless = DyxlessClient()
        try:
            dyxless_result = await dyxless.search_by_name(identification.director_name)
            if dyxless_result.get('status') and dyxless_result.get('data'):
                parsed = dyxless.parse_results(dyxless_result)
                deanon_results['dyxless'] = {
                    'status': 'success',
                    'counts': dyxless_result.get('counts', 0),
                    'data': parsed,
                    'raw': dyxless_result.get('data', []),
                }
                # Find best phone match using INN (highest priority)
                if identification.director_inn:
                    inn_match = dyxless.find_best_match(
                        parsed,
                        director_inn=identification.director_inn,
                        director_name=None,  # Only INN match
                    )
                    if inn_match:
                        found_phone = inn_match
                        found_by_inn = True
                        log.info('Phone found by INN match', inn=identification.director_inn)
                
                # If no INN match, try name match
                if not found_phone:
                    found_phone = dyxless.find_best_match(
                        parsed,
                        director_inn=None,
                        director_name=identification.director_name,
                    )
            else:
                deanon_results['dyxless'] = {
                    'status': 'not_found',
                    'message': dyxless_result.get('message'),
                    'data': [],
                }
        except Exception as e:
            log.error('Dyxless deanon failed', error=str(e))
            deanon_results['dyxless'] = {'status': 'error', 'error': str(e), 'data': []}
        finally:
            await dyxless.close()
        
        # 2. Search via VEKTOR (fallback if no INN match)
        vektor = VektorClient()
        try:
            vektor_phones = await vektor.search_by_fio(
                fio=identification.director_name,
                company_name=identification.legal_name or request.company_name,
                use_ai_matching=True,
            )
            if vektor_phones:
                deanon_results['vektor'] = {
                    'status': 'success',
                    'data': [{'phone': DyxlessClient.normalize_phone(p)} for p in vektor_phones],
                }
                vektor_phone = DyxlessClient.normalize_phone(vektor_phones[0])
            else:
                deanon_results['vektor'] = {'status': 'not_found', 'data': []}
        except Exception as e:
            log.error('VEKTOR deanon failed', error=str(e))
            deanon_results['vektor'] = {'status': 'error', 'error': str(e), 'data': []}
        finally:
            await vektor.close()
        
        # Use VEKTOR result only if no Dyxless match (INN match has priority)
        if not found_phone and vektor_phone:
            found_phone = vektor_phone
        
        # Save results
        now = datetime.utcnow()
        identification.deanon_results_json = json.dumps(deanon_results, ensure_ascii=False)
        identification.deanon_at = now
        if found_phone:
            identification.director_phone = found_phone
        
        await session.commit()
        
        log.info('Deanon completed', company=request.company_name, found_phone=bool(found_phone))
        
        return DeanonResultsResponse(
            success=True,
            director_name=identification.director_name,
            director_phone=found_phone,
            deanon_results=deanon_results,
            deanon_at=now.isoformat(),
        )


@router.get('/organizations/{company_name}/deanon-results')
async def get_deanon_results(
    company_name: str,
    _: str = Depends(verify_token),
):
    """Получить сохранённые результаты пробива."""
    import json
    from leadgen.core.database.models import CompanyIdentification
    
    async with get_session() as session:
        from sqlalchemy import select
        
        result = await session.execute(
            select(CompanyIdentification).where(CompanyIdentification.raw_name == company_name)
        )
        identification = result.scalar_one_or_none()
        
        if not identification:
            return {'success': False, 'error': 'Организация не найдена'}
        
        if not identification.deanon_results_json:
            return {'success': False, 'error': 'Пробив не выполнялся'}
        
        return {
            'success': True,
            'director_name': identification.director_name,
            'director_phone': identification.director_phone,
            'deanon_results': json.loads(identification.deanon_results_json),
            'deanon_at': identification.deanon_at.isoformat() if identification.deanon_at else None,
        }


_telegram_client = None
_phone_code_hash = None


@router.get('/telegram/status', response_model=TelegramSessionStatus)
async def get_telegram_status(_: str = Depends(verify_token)):
    """Получить статус Telegram сессии."""
    from telethon import TelegramClient
    from leadgen.config import settings
    import os
    
    session_path = '/app/vektor_session.session'
    
    if not os.path.exists(session_path):
        return TelegramSessionStatus(is_authorized=False)
    
    if not settings.telegram.api_id or not settings.telegram.api_hash:
        return TelegramSessionStatus(is_authorized=False)
    
    try:
        client = TelegramClient(
            '/app/vektor_session',
            int(settings.telegram.api_id),
            settings.telegram.api_hash
        )
        await client.connect()
        
        if await client.is_user_authorized():
            me = await client.get_me()
            await client.disconnect()
            return TelegramSessionStatus(
                is_authorized=True,
                phone=settings.telegram.phone,
                username=me.username,
                first_name=me.first_name,
            )
        
        await client.disconnect()
        return TelegramSessionStatus(is_authorized=False)
        
    except Exception as e:
        log.error('Telegram status check failed', error=str(e))
        return TelegramSessionStatus(is_authorized=False)


@router.post('/telegram/auth', response_model=TelegramAuthResponse)
async def start_telegram_auth(
    request: TelegramAuthRequest,
    _: str = Depends(verify_token),
):
    """Начать авторизацию Telegram - отправить код на телефон."""
    global _telegram_client, _phone_code_hash
    from telethon import TelegramClient
    from leadgen.config import settings
    
    if not settings.telegram.api_id or not settings.telegram.api_hash:
        return TelegramAuthResponse(success=False, error='Telegram API credentials not configured')
    
    try:
        _telegram_client = TelegramClient(
            '/app/vektor_session',
            int(settings.telegram.api_id),
            settings.telegram.api_hash
        )
        await _telegram_client.connect()
        
        result = await _telegram_client.send_code_request(request.phone)
        _phone_code_hash = result.phone_code_hash
        
        log.info('Telegram auth code sent', phone=request.phone[:4] + '****')
        
        return TelegramAuthResponse(
            success=True,
            phone_code_hash=_phone_code_hash,
        )
        
    except Exception as e:
        log.error('Telegram auth failed', error=str(e))
        if _telegram_client:
            await _telegram_client.disconnect()
            _telegram_client = None
        return TelegramAuthResponse(success=False, error=str(e))


@router.post('/telegram/verify', response_model=TelegramCodeResponse)
async def verify_telegram_code(
    request: TelegramCodeRequest,
    _: str = Depends(verify_token),
):
    """Подтвердить код из SMS и завершить авторизацию."""
    global _telegram_client, _phone_code_hash
    
    if not _telegram_client:
        return TelegramCodeResponse(success=False, error='Сначала запросите код авторизации')
    
    try:
        await _telegram_client.sign_in(
            phone=request.phone,
            code=request.code,
            phone_code_hash=request.phone_code_hash,
        )
        
        me = await _telegram_client.get_me()
        await _telegram_client.disconnect()
        
        _telegram_client = None
        _phone_code_hash = None
        
        log.info('Telegram auth completed', username=me.username)
        
        return TelegramCodeResponse(
            success=True,
            username=me.username,
            first_name=me.first_name,
        )
        
    except Exception as e:
        log.error('Telegram code verification failed', error=str(e))
        return TelegramCodeResponse(success=False, error=str(e))


@router.get('/vektor/balance', response_model=VektorBalanceResponse)
async def get_vektor_balance(_: str = Depends(verify_token)):
    """Получить баланс VEKTOR Bot."""
    from leadgen.deanon.vektor_client import VektorClient
    
    vektor = VektorClient()
    try:
        result = await vektor.get_balance()
        
        if result.get('success'):
            return VektorBalanceResponse(
                success=True,
                balance=result.get('balance', 0),
                raw_response=result.get('raw_response'),
            )
        else:
            return VektorBalanceResponse(
                success=False,
                error=result.get('error', 'Unknown error'),
            )
    except Exception as e:
        log.error('VEKTOR balance check failed', error=str(e))
        return VektorBalanceResponse(success=False, error=str(e))
    finally:
        await vektor.close()


class FNSConfigResponse(BaseModel):
    api_key_set: bool = False
    api_key_masked: Optional[str] = None


class FNSConfigRequest(BaseModel):
    api_key: Optional[str] = None


@router.get('/fns/config', response_model=FNSConfigResponse)
async def get_fns_config(_: str = Depends(verify_token)):
    """Получить текущие настройки FNS API."""
    from leadgen.enrichment.fns_client import FNS_API_KEY
    
    api_key_set = bool(FNS_API_KEY)
    api_key_masked = None
    if FNS_API_KEY and len(FNS_API_KEY) > 8:
        api_key_masked = FNS_API_KEY[:4] + '...' + FNS_API_KEY[-4:]
    
    return FNSConfigResponse(
        api_key_set=api_key_set,
        api_key_masked=api_key_masked,
    )


@router.post('/fns/config', response_model=FNSConfigResponse)
async def update_fns_config(
    config: FNSConfigRequest,
    _: str = Depends(verify_token)
):
    """Обновить настройки FNS API."""
    import leadgen.enrichment.fns_client as fns_module
    
    if config.api_key:
        fns_module.FNS_API_KEY = config.api_key
        log.info('FNS API key updated')
    
    api_key_set = bool(fns_module.FNS_API_KEY)
    api_key_masked = None
    if fns_module.FNS_API_KEY and len(fns_module.FNS_API_KEY) > 8:
        api_key_masked = fns_module.FNS_API_KEY[:4] + '...' + fns_module.FNS_API_KEY[-4:]
    
    return FNSConfigResponse(
        api_key_set=api_key_set,
        api_key_masked=api_key_masked,
    )


@router.get('/vektor/config', response_model=VektorConfigResponse)
async def get_vektor_config(_: str = Depends(verify_token)):
    """Получить текущие настройки VEKTOR Bot."""
    from leadgen.deanon.vektor_client import VektorClient
    
    try:
        from leadgen.config import settings as app_settings
        api_token_set = bool(app_settings.vektor.api_token)
    except Exception:
        api_token_set = False
    
    return VektorConfigResponse(
        bot_username=VektorClient.BOT_USERNAME,
        api_token_set=api_token_set,
    )


@router.post('/vektor/config', response_model=VektorConfigResponse)
async def update_vektor_config(
    config: VektorConfigRequest,
    _: str = Depends(verify_token)
):
    """Обновить настройки VEKTOR Bot."""
    from leadgen.deanon.vektor_client import VektorClient
    
    try:
        # Update runtime settings only (no .env file in container)
        if config.bot_username:
            VektorClient.BOT_USERNAME = config.bot_username
            log.info('VEKTOR bot username updated', bot_username=config.bot_username)
        
        api_token_set = False
        if config.api_token:
            try:
                from leadgen.config import settings as app_settings
                app_settings.vektor.api_token = config.api_token
                api_token_set = True
            except Exception:
                pass
            log.info('VEKTOR API token updated')
        
        return VektorConfigResponse(
            bot_username=VektorClient.BOT_USERNAME,
            api_token_set=api_token_set,
        )
        
    except Exception as e:
        log.error('Failed to update VEKTOR config', error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
