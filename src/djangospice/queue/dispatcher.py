
import uuid

from django.db import transaction

from djangospice.core.resolvers import get_instance_path

from .idempotency import idempotency_hash
from .celery import CeleryAdapter
from .enums import JobStatus
from .handle import JobHandle
from .options import DispatchOptions
from .queueable import Queueable
from .mixins import ShouldQueue
from .persistence import JobPersistence
from .runner import JobRunner


class JobDispatcher:

    @classmethod
    def dispatch(cls, job: Queueable, options: DispatchOptions | None = None) -> JobHandle:

        if not isinstance(job, Queueable):
            raise TypeError("Only Queueable instances can be dispatched.")

        options = options or DispatchOptions()

        job_id = str(job.id) or  str(uuid.uuid4())
        job_path = get_instance_path(job)
        payload = job.to_dict()

        fingerprint = idempotency_hash(job_path, payload)

        with transaction.atomic():

            _, is_new = JobPersistence.get_or_create(
                job_id=job_id,
                job_name=job.identifier,
                job_path=job_path,
                fingerprint=fingerprint,
                status=JobStatus.PENDING,
                scope=job.scope,
                key=job.key,
            )

            if not is_new:
                return JobHandle(job_id=job_id)

            job.status = JobStatus.PENDING

            if isinstance(job, ShouldQueue):
                CeleryAdapter.dispatch(
                    job=job,
                    job_path=job_path,
                    payload=job.to_dict(),
                    options=options,
                )

                return JobHandle(job_id=job_id)

        # Synchronous execution happens outside the transaction.
        JobRunner(job).run()

        return JobHandle(job_id=job_id)
