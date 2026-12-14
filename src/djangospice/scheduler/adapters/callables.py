
from __future__ import annotations

from typing import Any, Callable, Mapping

from django.utils.module_loading import import_string
from ..enums import ScheduleType
from ..definition import TaskDefinition
from ..dispatch import DispatchContext, DispatchResult
from .base import ScheduleTypeAdapter


class CallableAdapter(ScheduleTypeAdapter):
    """
    Execute scheduled Python callables.

    Supported targets:
        - Python functions
        - Bound methods
        - Callable objects
        - Dotted import paths

    Example:
        Schedule.call("myapp.tasks.generate_report").daily()
    """

    schedule_type = ScheduleType.CALL

    def resolve_callable(self,definition: TaskDefinition) -> Callable[..., Any]:

        schedule_target = definition.schedule_target

        if isinstance(schedule_target, str):
            schedule_target = import_string(schedule_target)

        if not callable(schedule_target):
            raise TypeError(
                f"Scheduled callable "
                f"{definition.target_ref!r} is not callable."
            )

        return schedule_target

    def build_arguments(self, definition: TaskDefinition) -> dict[str, Any]:
        """Build keyword arguments from the scheduled task payload."""

        payload = definition.payload

        if payload is None:
            return {}

        if not isinstance(payload, Mapping):
            raise TypeError("Scheduled callable payload must be a mapping of keyword arguments.")

        if not all(isinstance(key, str) for key in payload):
            raise TypeError("Scheduled callable payload keys must be strings.")

        return dict(payload)

    def dispatch(self, definition: TaskDefinition, context: DispatchContext) -> DispatchResult:
        """Execute the scheduled callable synchronously."""

        self.validate(definition)

        callback = self.resolve_callable(definition)
        arguments = self.build_arguments(definition)

        callback(**arguments)

        return DispatchResult(
            task_key=context.task_key,
            occurrence_key=context.occurrence_key,
            dispatched=True,
            reason="callable_executed",
        )


