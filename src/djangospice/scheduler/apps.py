import logging

from djangospice.package import AppConfig

logger = logging.getLogger(__name__)


class SchedulerConfig(AppConfig):
    name = "djangospice.scheduler"

    def ready(self):
        
        from .runtime import initialize_scheduler
        from .celery import register_scheduler_beat

        try:
            initialize_scheduler()
            register_scheduler_beat()
        except Exception:
            logger.exception("Failed to initialize Djangospice Scheduler.")
            raise