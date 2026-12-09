import logging
from typing import Any

from celery import shared_task

from .task import JobTask
from .trackable import TrackableTask

logger = logging.getLogger(__name__)


@shared_task(bind=True, base=TrackableTask, name="djangospice.queue.execute")
def execute(self, job_path: str, payload: dict[str, Any]) -> None:

    task_id = self.request.id

    try:
        task = JobTask.construct(
            job_path=job_path,
            payload=payload,
        )
        
        task.execute(task=self)

    except Exception:
        logger.exception("[%s] Failed to reconstruct job execution context.", task_id)
        raise
