from __future__ import annotations

import logging
import time
from typing import Any

from .enums import JobStatus
from .exceptions import JobCancelled
from .lifecycle import JobLifecycle
from .persistence import JobPersistence
from .queueable import Queueable

logger = logging.getLogger(__name__)


class JobRunner:

    def __init__(self, job: Queueable):
        if not isinstance(job, Queueable):
            raise TypeError("Execution requires a Queueable instance.")

        self.job = job

    def run(self) -> Any:
        """
        Execute a queueable job synchronously.

        Both direct dispatch and Celery workers use this method.
        """

        execution_id = self.job.id

        # Check whether cancellation was requested before execution.
        if JobPersistence.is_cancelled(execution_id=execution_id):
            self._cancel()
            raise JobCancelled(
                f"Job {execution_id} has been cancelled."
            )

        self._start()

        started_at = time.monotonic()

        try:
            result = self.job.handle()

            # Handle cancellation requested during execution.
            self.job.check_cancelled()

            self._complete()

            return result

        except JobCancelled:
            self._cancel()
            raise

        except Exception as exception:
            self._fail(exception)
            raise

        finally:
            elapsed = time.monotonic() - started_at

            logger.debug(
                "Job %s finished execution attempt in %.3f seconds.",
                execution_id,
                elapsed,
            )

    def _start(self) -> None:

        JobPersistence.start(self.job.id)

        self.job.status = JobStatus.STARTED

        JobLifecycle.started(self.job)

    def _complete(self) -> None:

        JobPersistence.complete(self.job.id)

        self.job.status = JobStatus.SUCCESS

        JobLifecycle.completed(self.job)

    def _fail(self, exception: Exception) -> None:

        JobPersistence.fail(
            execution_id=self.job.id,
            exception=exception,
        )

        self.job.status = JobStatus.FAILURE

        JobLifecycle.failed(
            self.job,
            exception=exception,
        )

        logger.exception(
            "Job execution failed: %s (id=%s)",
            self.job.identifier,
            self.job.id,
            exc_info=exception,
        )

    def _cancel(self) -> None:

        execution = JobPersistence.find(pk=self.job.id)

        if execution and execution.status != JobStatus.CANCELLED:
            JobPersistence.cancelled(self.job.id)

        self.job.status = JobStatus.CANCELLED
