from datetime import datetime
from .dispatcher import JobDispatcher
from .handle import JobHandle
from .options import DispatchOptions
from .queueable import Queueable


class Queue:

    @classmethod
    def push(cls, job: Queueable, queue: str | None = None, priority: int | None = None, countdown: int | None = None,   eta :datetime | None = None) -> JobHandle:
        
        priority = priority or job.priority
        countdown = countdown or job.countdown
        eta = eta or job.eta

        options = DispatchOptions(
            queue=queue, 
            priority=priority, 
            countdown=countdown,
            eta=eta
        )

        return JobDispatcher.dispatch(job=job, options=options)


    @classmethod
    def get(cls, job_id: str) -> JobHandle:
        return JobHandle(job_id)