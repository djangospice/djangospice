from dataclasses import dataclass
from typing import Any, Type

from djangospice.core.resolvers import resolve_class
from .queueable import Queueable
from .result import JobResult
from .worker import JobWorker


@dataclass
class JobTask:
    job: Queueable

    @classmethod
    def construct(cls, job_path: str, payload: dict[str, Any]) -> "JobTask":
        job_cls: Type[Queueable] = resolve_class(job_path)
        job = job_cls.from_dict(payload)
        return cls(job=job)

    def execute(self, task: Any) -> JobResult:
        return JobWorker(task=task).execute(self.job)
