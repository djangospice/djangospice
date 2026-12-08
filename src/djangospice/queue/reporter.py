
from __future__ import annotations

import logging
from typing import Any

from celery import Task

from djangospice.socket.broadcast import Broadcast

from .lifecycle import JobLifecycle
from .enums import JobStatus, JobEvent
from .queueable import Queueable
from .persistence import JobPersistence


logger = logging.getLogger(__name__)


class JobReporter:
    """
    Coordinates job lifecycle persistence, Celery state reporting
    and realtime broadcasting.
    """

    CELERY_STATES = {
        JobStatus.PENDING: "PENDING",
        JobStatus.STARTED: "STARTED",
        JobStatus.PROGRESS: "PROGRESS",
        JobStatus.RETRY: "RETRY",
        JobStatus.SUCCESS: "SUCCESS",
        JobStatus.FAILURE: "FAILURE",
    }

    def __init__(self, task: Task | None = None) -> None:
        self.task = task

    def publish(self, job: Queueable, event: JobEvent, **extra: Any) -> None:

        data = {
            **job.to_status(),
            **extra,
        }

        # Celery monitoring must not interfere with job execution.
        if self.task:
            try:
                self.task.update_state(
                    state=self.CELERY_STATES.get(
                        job.status,
                        "PENDING",
                    ),
                    meta=data,
                )
            except Exception:
                logger.exception(
                    "Failed to update Celery state for job %s",
                    job.id,
                )

        # Realtime broadcasting is independent of persistence.
        try:
            Broadcast.event(
                event=event,
                user=job.user_id,
                data=data,
            )
        except Exception:
            logger.exception(
                "Failed to broadcast event %s for job %s",
                event,
                job.id,
            )

    def pending(self, job: Queueable) -> None:
        JobPersistence.pending(execution_id=job.id)

        job.status = JobStatus.PENDING

        self.publish(
            job=job, 
            event=JobEvent.PENDING
        )

    def started(self, job: Queueable) -> None:
        JobPersistence.start(execution_id=job.id)

        job.status = JobStatus.STARTED

        JobLifecycle.started(job)

        self.publish(
            job=job, 
            event=JobEvent.STARTED
        )

    def progress(self, job: Queueable, current: int, total: int, message: str = "", **extra: Any) -> None:

        if current < 0 or total < 0:
            raise ValueError("Job progress values cannot be negative.")

        if total and current > total:
            raise ValueError("Job progress cannot exceed total.")

        JobPersistence.progress(execution_id=job.id)

        job.current = current
        job.total = total
        job.status = JobStatus.PROGRESS

        JobLifecycle.progressed(
            job,
            message=message,
            **extra,
        )

        self.publish(
            job=job, 
            event=JobEvent.PROGRESSED, 
            message=message, 
            **extra
        )

    def retry(self, job: Queueable, exception: Exception, countdown: int = 0) -> None:

        JobPersistence.retry(execution_id=job.id, exception=exception)

        job.status = JobStatus.RETRY

        JobLifecycle.retry(
            job,
            exception=exception,
            countdown=countdown,
        )

        self.publish(
            job=job, 
            event=JobEvent.RETRIED, 
            error=str(exception), 
            countdown=countdown
        )

    def completed(self, job: Queueable, job_result: Any = None) -> None:

        JobPersistence.complete(execution_id=job.id)

        if job.total:
            job.current = job.total

        job.status = JobStatus.SUCCESS

        result = job_result.result if job_result else None

        JobLifecycle.completed(
            job,
            result=result,
        )

        self.publish(
            job=job, 
            event=JobEvent.COMPLETED, 
            result=result
        )

    def failed(self, job: Queueable, exception: Exception) -> None:

        JobPersistence.fail(execution_id=job.id, exception=exception)

        job.status = JobStatus.FAILURE

        JobLifecycle.failed(
            job,
            exception=exception,
        )

        self.publish(
            job=job,
            event=JobEvent.FAILED,
            error=str(exception),
        )
