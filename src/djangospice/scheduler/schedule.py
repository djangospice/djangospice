from typing import Any

from .exceptions import InvalidScheduleError
from .task import ScheduledTask
from .enums import ScheduleType


class Schedule:
    """Collects scheduled task definitions for one application or namespace."""

    def __init__(self, namespace: str = "default"):
        if not namespace or not isinstance(namespace, str):
            raise InvalidScheduleError("Schedule namespace must be a non-empty string.")
        self.namespace = namespace
        self._tasks: list[ScheduledTask] = []

    def job(self, schedule_target: Any, id: str | None = None, name: str | None = None) -> ScheduledTask:
        task = ScheduledTask(schedule_target, ScheduleType.JOB, self.namespace, id)
        if name:
            task.name_as(name)
        self._tasks.append(task)
        return task

    def command(self, command: str, id: str | None = None, name: str | None = None) -> ScheduledTask:
        if not isinstance(command, str) or not command.strip():
            raise InvalidScheduleError("command() expects a non-empty command name.")
        task = ScheduledTask(command.strip(), ScheduleType.COMMAND, self.namespace, id)
        if name:
            task.name_as(name)
        self._tasks.append(task)
        return task

    def call(self, callback: Any, id: str | None = None, name: str | None = None) -> ScheduledTask:
        if not callable(callback) and not isinstance(callback, str):
            raise InvalidScheduleError("call() expects a callable or dotted import path.")
        task = ScheduledTask(callback, ScheduleType.CALL, self.namespace, id)
        if name:
            task.name_as(name)
        self._tasks.append(task)
        return task

    @property
    def tasks(self) -> tuple[ScheduledTask, ...]:
        return tuple(self._tasks)

    def definitions(self):
        return tuple(task.build() for task in self._tasks)
