"""
Celery application — wired in M2.

Run worker:
    celery -A app.workers.celery_app worker --loglevel=info

Run beat (scheduled scrapes):
    celery -A app.workers.celery_app beat --loglevel=info
"""

from app.core.config import get_settings

settings = get_settings()

# M2: uncomment and register tasks
# from celery import Celery
#
# celery_app = Celery(
#     "trend_hunter",
#     broker=settings.celery_broker_url,
#     backend=settings.celery_result_backend,
# )
# celery_app.conf.task_routes = {"app.workers.tasks.*": {"queue": "default"}}
