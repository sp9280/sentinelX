"""Celery application and background tasks with logical queue routing."""

from app.core.config import get_settings

settings = get_settings()

try:
    from celery import Celery

    celery_app = Celery(
        "sentinelx",
        broker=settings.celery_broker_url,
        backend=settings.celery_result_backend,
    )
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_routes={
            "app.worker.task_process_event": {"queue": "ingestion"},
            "app.worker.task_evaluate_detection": {"queue": "detection"},
            "app.worker.task_correlate_incident": {"queue": "correlation"},
            "app.worker.task_deliver_notification": {"queue": "notifications"},
            "app.worker.task_generate_report": {"queue": "reports"},
            "app.worker.task_retention_cleanup": {"queue": "maintenance"},
        },
        task_default_retry_delay=15,
        task_max_retries=3,
    )

    @celery_app.task(name="app.worker.task_process_event", bind=True)
    def task_process_event(self, organization_id: str, event_id: str) -> dict:
        return {"status": "processed", "organization_id": organization_id, "event_id": event_id}

    @celery_app.task(name="app.worker.task_evaluate_detection", bind=True)
    def task_evaluate_detection(self, organization_id: str, event_id: str) -> dict:
        return {"status": "evaluated", "organization_id": organization_id, "event_id": event_id}

    @celery_app.task(name="app.worker.task_correlate_incident", bind=True)
    def task_correlate_incident(self, organization_id: str, match_id: str) -> dict:
        return {"status": "correlated", "organization_id": organization_id, "match_id": match_id}

    @celery_app.task(name="app.worker.task_deliver_notification", bind=True)
    def task_deliver_notification(self, organization_id: str, notification_id: str) -> dict:
        return {
            "status": "delivered",
            "organization_id": organization_id,
            "notification_id": notification_id,
        }

    @celery_app.task(name="app.worker.task_generate_report", bind=True)
    def task_generate_report(self, organization_id: str, report_job_id: str) -> dict:
        return {
            "status": "completed",
            "organization_id": organization_id,
            "report_job_id": report_job_id,
        }

    @celery_app.task(name="app.worker.task_retention_cleanup", bind=True)
    def task_retention_cleanup(self) -> dict:
        return {"status": "cleaned"}

except ImportError:
    celery_app = None
