
from __future__ import annotations

from typing import Any, Mapping

from django.core.management import call_command

from ..enums import ScheduleType
from ..definition import TaskDefinition
from ..dispatch import DispatchContext, DispatchResult
from .base import ScheduleTypeAdapter


class CommandAdapter(ScheduleTypeAdapter):
    """
    Execute scheduled Django management commands.

    Additional command options can also be supplied directly
    in the payload.
    """

    schedule_type = ScheduleType.COMMAND

    def resolve_command(self, definition: TaskDefinition) -> str:
        """Resolve and validate the management command name."""

        command = definition.schedule_target

        if not isinstance(command, str) or not command.strip():
            raise ValueError(
                "A scheduled management command must be a non-empty string.")

        return command.strip()

    def build_arguments(self, definition: TaskDefinition) -> tuple[list[Any], dict[str, Any]]:
        """Build positional arguments and keyword options."""

        payload = definition.payload

        if not isinstance(payload, Mapping):
            raise TypeError("Scheduled command payload must be a mapping.")

        payload = dict(payload)

        args = payload.pop("args", [])
        options = payload.pop("options", {})

        if not isinstance(args, (list, tuple)):
            raise TypeError("Scheduled command payload 'args' must be a list or tuple.")

        if not isinstance(options, Mapping):
            raise TypeError("Scheduled command payload 'options' must be a mapping.")

        options = {
            **payload,
            **dict(options),
        }

        if not all(isinstance(key, str) for key in options):
            raise TypeError("Scheduled command option names must be strings.")

        return list(args), options

    def dispatch(self, definition: TaskDefinition, context: DispatchContext) -> DispatchResult:
        """Execute the Django management command synchronously."""

        self.validate(definition)

        command = self.resolve_command(definition)
        args, options = self.build_arguments(definition)

        call_command(
            command,
            *args,
            **options,
        )

        return DispatchResult(
            task_key=context.task_key,
            occurrence_key=context.occurrence_key,
            dispatched=True,
            reason=f"command_executed:{command}",
        )

