"""
Celery Application Configuration
Background task processing for data collection and ML inference
"""

from celery import Celery
from celery.schedules import crontab

from app.config import settings

# Create Celery application
celery_app = Celery(
    "artha",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "tasks.scheduled_tasks",
        "tasks.async_tasks",
    ],
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    
    # Task execution settings
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_time_limit=300,  # 5 minutes max per task
    task_soft_time_limit=240,  # Soft limit at 4 minutes
    
    # Worker settings
    worker_prefetch_multiplier=1,
    worker_concurrency=4,
    
    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    
    # Beat schedule (cron jobs)
    beat_schedule={
        # Collect US market data after market close (4:00 AM IST)
        "collect-us-data": {
            "task": "tasks.scheduled_tasks.collect_us_market_data",
            "schedule": crontab(hour=4, minute=0),
            "options": {"queue": "data_collection"},
        },
        
        # Collect Asian market data (6:00 AM IST, hourly until 9:00 AM)
        "collect-asia-data": {
            "task": "tasks.scheduled_tasks.collect_asia_market_data",
            "schedule": crontab(hour="6,7,8", minute=0),
            "options": {"queue": "data_collection"},
        },
        
        # Collect SGX Nifty (every 5 minutes from 7:00 AM to 9:15 AM IST)
        "collect-sgx-nifty": {
            "task": "tasks.scheduled_tasks.collect_sgx_nifty",
            "schedule": crontab(hour="7,8,9", minute="*/5"),
            "options": {"queue": "data_collection"},
        },
        
        # Collect news headlines (every 15 minutes)
        "collect-news": {
            "task": "tasks.scheduled_tasks.collect_news_headlines",
            "schedule": crontab(minute="*/15"),
            "options": {"queue": "data_collection"},
        },
        
        # Generate morning prediction (8:00 AM IST)
        "generate-prediction": {
            "task": "tasks.scheduled_tasks.generate_daily_prediction",
            "schedule": crontab(hour=8, minute=0),
            "options": {"queue": "ml_inference"},
        },
        
        # Send morning alerts (8:30 AM IST)
        "send-morning-alerts": {
            "task": "tasks.scheduled_tasks.send_morning_summary",
            "schedule": crontab(hour=8, minute=30),
            "options": {"queue": "alerts"},
        },
        
        # Collect FII/DII data (6:00 PM IST)
        "collect-fii-dii": {
            "task": "tasks.scheduled_tasks.collect_fii_dii_data",
            "schedule": crontab(hour=18, minute=0),
            "options": {"queue": "data_collection"},
        },
        
        # Calculate prediction accuracy (3:45 PM IST)
        "calculate-accuracy": {
            "task": "tasks.scheduled_tasks.calculate_prediction_accuracy",
            "schedule": crontab(hour=15, minute=45),
            "options": {"queue": "ml_inference"},
        },
    },
    
    # Task routing
    task_routes={
        "tasks.scheduled_tasks.collect_*": {"queue": "data_collection"},
        "tasks.scheduled_tasks.generate_*": {"queue": "ml_inference"},
        "tasks.scheduled_tasks.send_*": {"queue": "alerts"},
    },
)

# Optional: Task event monitoring
if settings.debug:
    celery_app.conf.update(
        worker_send_task_events=True,
        task_send_sent_event=True,
    )
