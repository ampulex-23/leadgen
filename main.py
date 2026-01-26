import asyncio
import sys
from pathlib import Path
from contextlib import asynccontextmanager

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn

from leadgen.config import settings
from leadgen.api import router as api_router
from leadgen.config.logging import setup_logging, get_logger
from leadgen.core.database import init_db, get_session
from leadgen.core.database.crud import LeadCRUD, CompanyCRUD

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    setup_logging(debug=settings.debug)
    log.info('Starting LeadGen System', app_name=settings.app_name)
    
    # Initialize database with retry
    for attempt in range(5):
        try:
            log.info('Initializing database...', attempt=attempt + 1)
            await init_db()
            log.info('Database initialized')
            break
        except Exception as e:
            log.warning('Database init failed, retrying...', error=str(e), attempt=attempt + 1)
            if attempt < 4:
                await asyncio.sleep(2)
            else:
                log.error('Database init failed after 5 attempts')
    
    yield
    
    log.info('Shutting down LeadGen System')


app = FastAPI(
    title='LeadGen System',
    description='Lead Generation & Data Enrichment API',
    version='1.0.0',
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(api_router)

# Mount static files for frontend
static_path = Path('/app/static')
if static_path.exists():
    app.mount('/assets', StaticFiles(directory=static_path / 'assets'), name='assets')


@app.get('/')
async def root():
    """Serve frontend or health check."""
    index_path = Path('/app/static/index.html')
    if index_path.exists():
        return FileResponse(index_path)
    return {
        'status': 'ok',
        'app': settings.app_name,
        'version': '1.0.0',
    }


@app.get('/health')
async def health():
    """Health check for monitoring."""
    return {'status': 'healthy'}


@app.get('/callback')
async def oauth_callback(code: str = None, error: str = None):
    """OAuth callback for HH.ru and other services."""
    if error:
        return {'status': 'error', 'error': error}
    if code:
        return {
            'status': 'ok',
            'message': 'Authorization code received',
            'code': code,
            'next_step': 'Exchange this code for access token via API',
        }
    return {'status': 'waiting', 'message': 'No code received'}


@app.get('/api/stats')
async def get_stats():
    """Get system statistics."""
    async with get_session() as session:
        lead_crud = LeadCRUD(session)
        company_crud = CompanyCRUD(session)
        
        # Get counts
        leads = await lead_crud.get_all(limit=1)
        companies = await company_crud.get_all(limit=1)
        
        return {
            'leads_count': len(leads) if leads else 0,
            'companies_count': len(companies) if companies else 0,
        }


@app.get('/api/leads')
async def get_leads(skip: int = 0, limit: int = 100):
    """Get leads list."""
    async with get_session() as session:
        lead_crud = LeadCRUD(session)
        leads = await lead_crud.get_all(skip=skip, limit=limit)
        return {'leads': [{'id': l.id, 'source': l.source.value, 'company_name': l.company_name, 'status': l.status.value} for l in leads]}


@app.get('/api/companies')
async def get_companies(skip: int = 0, limit: int = 100):
    """Get companies list."""
    async with get_session() as session:
        company_crud = CompanyCRUD(session)
        companies = await company_crud.get_all(skip=skip, limit=limit)
        return {'companies': [{'id': c.id, 'inn': c.inn, 'name': c.name_short or c.name_full, 'revenue': c.revenue} for c in companies]}


if __name__ == '__main__':
    uvicorn.run(
        'leadgen.main:app',
        host='0.0.0.0',
        port=8000,
        reload=settings.debug,
    )
