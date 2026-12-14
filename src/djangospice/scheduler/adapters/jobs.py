
from __future__ import annotations

from typing import Any

from django.utils.module_loading import import_string

from djangospice.queue import Queue, Queueable

from ..enums import ScheduleType
from ..definition import TaskDefinition
from ..dispatch import DispatchContext, DispatchResult
from .base import ScheduleTypeAdapter


class JobAdapter(ScheduleTypeAdapter):
    """
    Dispatch scheduled jobs through Djangospice Queues.

    """

    schedule_type = ScheduleType.JOB

    def resolve_job_class(self, definition: TaskDefinition) -> type[Queueable]:
        """
        Resolve the configured job into a Queueable subclass.

        Supported targets:
            - Queueable subclass
            - Queueable instance
            - Dotted Python import path
        """

        schedule_target: Any = definition.schedule_target

        if isinstance(schedule_target, Queueable):
            job_class = type(schedule_target)

        elif isinstance(schedule_target, type):
            job_class = schedule_target

        elif isinstance(schedule_target, str):
            resolved = import_string(schedule_target)

            if isinstance(resolved, Queueable):
                job_class = type(resolved)
            else:
                job_class = resolved

        else:
            raise TypeError(
                f"Scheduled job {definition.target_ref!r} must resolve to a Queueable class or instance.")

        if (not isinstance(job_class, type) or not issubclass(job_class, Queueable)):
            raise TypeError(f"Scheduled job {definition.target_ref!r} is not a Queueable subclass.")

        return job_class

    def build_job(self, definition: TaskDefinition) -> Queueable:
        """
        Construct a fresh Queueable instance.

        The immutable schedule payload is converted into a dictionary
        before being passed as keyword arguments to the job constructor.
        """

        job_class = self.resolve_job_class(definition)
        payload = dict(definition.payload)

        try:
            job = job_class(**payload)

        except TypeError as exc:
            raise TypeError(
                f"Could not construct scheduled job "
                f"{definition.target_ref!r} from its configured "
                f"payload: {exc}"
            ) from exc

        if not isinstance(job, Queueable):
            raise TypeError(
                f"Scheduled job constructor "
                f"{definition.target_ref!r} did not return "
                "a Queueable instance."
            )

        return job

    def dispatch(self, definition: TaskDefinition, context: DispatchContext) -> DispatchResult:
        """Dispatch a scheduled job through Djangospice Queues."""

        self.validate(definition)

        job = self.build_job(definition)

        handle = Queue.push(
            job,
            queue=definition.queue,
            priority=definition.priority,
        )

        return DispatchResult(
            task_key=context.task_key,
            occurrence_key=context.occurrence_key,
            dispatched=True,
            handle=handle,
            reason="queued",
        )

