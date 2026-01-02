from celery import Celery
from celery.schedules import crontab

from leadgen.config import settings

celery_app = Celery(
    'leadgen',
    broker=settings.redis.url,
    backend=settings.redis.url,
    include=[
        'leadgen.core.queue.tasks',
    ]
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Europe/Moscow',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour
    worker_prefetch_multiplier=1,
    worker_concurrency=4,
)

celery_app.conf.beat_schedule = {
    'scrape-hh-every-30-min': {
        'task': 'leadgen.core.queue.tasks.scrape_hh',
        'schedule': crontab(minute='*/30'),
    },
    'scrape-avito-every-hour': {
        'task': 'leadgen.core.queue.tasks.scrape_avito',
        'schedule': crontab(minute=0),
    },
    'scrape-yandex-maps-daily': {
        'task': 'leadgen.core.queue.tasks.scrape_yandex_maps',
        'schedule': crontab(hour=3, minute=0),
    },
    'scrape-2gis-daily': {
        'task': 'leadgen.core.queue.tasks.scrape_twogis',
        'schedule': crontab(hour=4, minute=0),
    },
    'process-new-leads': {
        'task': 'leadgen.core.queue.tasks.process_new_leads',
        'schedule': crontab(minute='*/5'),
    },
    'export-daily-report': {
        'task': 'leadgen.core.queue.tasks.export_daily_report',
        'schedule': crontab(hour=8, minute=0),
    },
    'reset-daily-counters': {
        'task': 'leadgen.core.queue.tasks.reset_daily_counters',
        'schedule': crontab(hour=0, minute=0),
    },
}
