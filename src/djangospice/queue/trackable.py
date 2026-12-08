import logging

from celery import Task
from .persistence import JobPersistence

logger = logging.getLogger(__name__)


class TrackableTask(Task):
    """
    Tracks failures reported by the Celery task lifecycle.
    """

    abstract = True

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        try:
            JobPersistence.fail(
                execution_id=task_id,
                exception=exc,
                traceback=str(einfo) if einfo else None,
            )

        except Exception:
            logger.exception("Could not persist failure for job execution %s", task_id)

        return super().on_failure(exc, task_id, args, kwargs, einfo)