import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from leadgen.config import settings
from leadgen.config.logging import setup_logging, get_logger
from leadgen.core.database import init_db

log = get_logger(__name__)


async def main():
    """Main entry point for LeadGen system."""
    setup_logging(debug=settings.debug)
    log.info('Starting LeadGen System', app_name=settings.app_name)
    
    # Initialize database
    log.info('Initializing database...')
    await init_db()
    log.info('Database initialized')
    
    # Start Celery worker in separate process or use beat scheduler
    log.info('LeadGen System ready')
    log.info('Run Celery worker: celery -A leadgen.core.queue.celery_app worker --loglevel=info')
    log.info('Run Celery beat: celery -A leadgen.core.queue.celery_app beat --loglevel=info')


if __name__ == '__main__':
    asyncio.run(main())
