from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "brewrewards",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.jobs"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "retry-wallet-outbox-every-minute": {
            "task": "app.tasks.jobs.retry_wallet_outbox",
            "schedule": 60.0,
        },
        "send-weekly-inactivity-reminders": {
            "task": "app.tasks.jobs.send_all_inactivity_reminders",
            "schedule": crontab(hour=9, minute=0, day_of_week="mon"),
        },
    },
)
