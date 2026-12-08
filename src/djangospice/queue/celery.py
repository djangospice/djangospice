from __future__ import annotations

import logging

from django.db import transaction

from .lifecycle import JobLifecycle
from .persistence import JobPersistence
from .options import DispatchOptions
from .queueable import Queueable
from .tasks import execute

logger = logging.getLogger(__name__)


class CeleryAdapter:

    @classmethod
    def dispatch(cls, job: Queueable, job_path: str, payload: dict, options: DispatchOptions) -> None:

        if not job.id:
            raise ValueError("Job must have an ID before dispatch.")

        task_options = {
            "task_id": job.id,
        }

        if options.queue is not None:
            task_options["queue"] = options.queue

        if options.priority is not None:
            task_options["priority"] = options.priority

        if options.countdown is not None:
            task_options["countdown"] = options.countdown

        if options.eta is not None:
            task_options["eta"] = options.eta

        if options.expires is not None:
            task_options["expires"] = options.expires

        if job.soft_time_limit is not None:
            task_options["soft_time_limit"] = job.soft_time_limit

        if job.time_limit is not None:
            task_options["time_limit"] = job.time_limit

        def publish() -> None:
            try:
                execute.apply_async(
                    args=(job_path, payload),
                    **task_options,
                )

            except Exception as exc:
                JobPersistence.dispatch_failed(job.id, exc)
                JobLifecycle.dispatch_failed(job,exception=exc)
                logger.exception("Failed to dispatch job %s.", job.id)
                raise

        transaction.on_commit(publish)