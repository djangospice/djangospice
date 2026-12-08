from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Callable, Mapping

from .exceptions import InvalidScheduleError
from .expressions import validate_cron
from .timezone import get_timezone
from .enums import ScheduleType

Condition = Callable[[], bool]


@dataclass(frozen=True, slots=True)
class TaskDefinition:
    task_id: str
    schedule_type: str
    schedule_target: Any = field(repr=False, compare=False)
    target_ref: str
    expression: str
    name: str = ""
    description: str = ""
    namespace: str = "default"
    timezone: str | None = None
    conditions: tuple[Condition, ...] = field(default_factory=tuple, repr=False, compare=False)
    skip_conditions: tuple[Condition, ...] = field(default_factory=tuple, repr=False, compare=False)
    queue: str | None = None
    priority: int | None = None
    payload: Mapping[str, Any] = field(default_factory=dict, repr=False)
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.task_id or not isinstance(self.task_id, str):
            raise InvalidScheduleError("Scheduled task id must be a non-empty string.")
        if self.schedule_type not in {ScheduleType.JOB, ScheduleType.COMMAND, ScheduleType.CALL}:
            raise InvalidScheduleError(f"Unsupported schedule type: {self.schedule_type!r}")
        object.__setattr__(self, "expression", validate_cron(self.expression))
        get_timezone(self.timezone)
        object.__setattr__(self, "conditions", tuple(self.conditions))
        object.__setattr__(self, "skip_conditions", tuple(self.skip_conditions))
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))
        if self.priority is not None and not isinstance(self.priority, int):
            raise InvalidScheduleError("Priority must be an integer or None.")

    @property
    def key(self) -> str:
        return f"{self.namespace}:{self.task_id}"

    def should_run(self) -> bool:
        """Evaluate conditions. Exceptions are deliberately surfaced to the caller."""
        if not self.enabled:
            return False
        if any(condition() for condition in self.skip_conditions):
            return False
        return all(condition() for condition in self.conditions)
