from __future__ import annotations

import logging
from typing import Any

from django.dispatch import Signal

from . import signals
from .queueable import Queueable

logger = logging.getLogger(__name__)


class JobLifecycle:

    @classmethod
    def emit(cls, signal: Signal, job: Queueable, **kwargs: Any) -> None:

        responses = signal.send_robust(
            sender=type(job),
            job=job,
            **kwargs,
        )

        for receiver, response in responses:
            if isinstance(response, Exception):
                logger.error(
                    "Job lifecycle receiver %r failed for job %s.",
                    receiver,
                    job.id,
                    exc_info=(
                        type(response),
                        response,
                        response.__traceback__,
                    ),
                )

    @classmethod
    def dispatched(cls, job: Queueable) -> None:
        cls.emit(signals.job_dispatched, job)

    @classmethod
    def started(cls, job: Queueable) -> None:
        cls.emit(signals.job_started, job)

    @classmethod
    def progressed(
        cls,
        job: Queueable,
        *,
        message: str = "",
        **extra: Any,
    ) -> None:
        cls.emit(
            signals.job_progressed,
            job,
            message=message,
            **extra,
        )

    @classmethod
    def retry(
        cls,
        job: Queueable,
        *,
        exception: Exception,
        countdown: int = 0,
    ) -> None:
        cls.emit(
            signals.job_retrying,
            job,
            exception=exception,
            countdown=countdown,
        )

    @classmethod
    def completed(
        cls,
        job: Queueable,
        *,
        result: Any = None,
    ) -> None:
        cls.emit(
            signals.job_completed,
            job,
            result=result,
        )

    @classmethod
    def failed(
        cls,
        job: Queueable,
        *,
        exception: Exception,
    ) -> None:
        cls.emit(
            signals.job_failed,
            job,
            exception=exception,
        )

    @classmethod
    def dispatch_failed(
        cls,
        job: Queueable,
        *,
        exception: Exception,
    ) -> None:
        cls.emit(
            signals.job_dispatch_failed,
            job,
            exception=exception,
        )