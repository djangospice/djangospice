from collections.abc import Callable, Sequence
from datetime import time
from typing import Any

from . import frequencies
from .definition import TaskDefinition
from .exceptions import InvalidScheduleError
from .expressions import validate_cron
from .enums import ScheduleType


def target_path(schedule_target: Any, schedule_type: str) -> str:
    if schedule_type == ScheduleType.COMMAND:
        return str(schedule_target)

    if isinstance(schedule_target, str):
        return schedule_target

    obj = (
        schedule_target
        if isinstance(schedule_target, type)
        else type(schedule_target) if schedule_type == ScheduleType.JOB
        else schedule_target
    )

    module = getattr(obj, "__module__", None)
    qualname = (
        getattr(obj, "__qualname__", None)
        or getattr(obj, "__name__", None)
    )

    if module and qualname:
        return f"{module}.{qualname}"

    raise InvalidScheduleError(
        "Target must be a class/instance, import path, command name, "
        "or importable callable."
    )


class ScheduledTask:
    """
    Mutable fluent builder that freezes into TaskDefinition.

    Frequency methods delegate to djangospice.schedule.frequencies.
    """

    def __init__(
        self,
        schedule_target: Any,
        schedule_type: str,
        namespace: str = "default",
        task_id: str | None = None,
    ):
        self.schedule_target = schedule_target
        self.schedule_type = schedule_type
        self.namespace = namespace

        self.task_id = task_id or target_path(schedule_target, schedule_type)

        self._name = self.task_id.rsplit(".", 1)[-1]
        self._description = ""

        self.expression: str | None = None
        self.timezone_name: str | None = None

        self.conditions: list[Callable[[], bool]] = []
        self.skip_conditions: list[Callable[[], bool]] = []

        self.queue: str | None = None
        self.priority: int | None = None

        self.payload: dict[str, Any] = {}

        self.is_enabled = True

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _set_expression(self, expression: str):
        self.expression = validate_cron(expression)
        return self

    # ------------------------------------------------------------------
    # Custom cron
    # ------------------------------------------------------------------

    def cron(self, expression: str):
        return self._set_expression(
            frequencies.cron(expression)
        )

    # ------------------------------------------------------------------
    # Minute frequencies
    # ------------------------------------------------------------------

    def every_minute(self):
        return self._set_expression(
            frequencies.every_minute()
        )

    def every_minutes(self, interval: int):
        return self._set_expression(
            frequencies.every_minutes(interval)
        )

    def every_two_minutes(self):
        return self._set_expression(
            frequencies.every_two_minutes()
        )

    def every_three_minutes(self):
        return self._set_expression(
            frequencies.every_three_minutes()
        )

    def every_four_minutes(self):
        return self._set_expression(
            frequencies.every_four_minutes()
        )

    def every_five_minutes(self):
        return self._set_expression(
            frequencies.every_five_minutes()
        )

    def every_ten_minutes(self):
        return self._set_expression(
            frequencies.every_ten_minutes()
        )

    def every_fifteen_minutes(self):
        return self._set_expression(
            frequencies.every_fifteen_minutes()
        )

    def every_thirty_minutes(self):
        return self._set_expression(
            frequencies.every_thirty_minutes()
        )

    # ------------------------------------------------------------------
    # Hourly frequencies
    # ------------------------------------------------------------------

    def hourly(self):
        return self._set_expression(
            frequencies.hourly()
        )

    def hourly_at(self, minute: int = 0):
        return self._set_expression(
            frequencies.hourly_at(minute)
        )

    def every_hours(
        self,
        interval: int,
        minute: int = 0,
    ):
        return self._set_expression(
            frequencies.every_hours(interval, minute)
        )

    def every_two_hours(self, minute: int = 0):
        return self._set_expression(
            frequencies.every_two_hours(minute)
        )

    def every_three_hours(self, minute: int = 0):
        return self._set_expression(
            frequencies.every_three_hours(minute)
        )

    def every_four_hours(self, minute: int = 0):
        return self._set_expression(
            frequencies.every_four_hours(minute)
        )

    def every_six_hours(self, minute: int = 0):
        return self._set_expression(
            frequencies.every_six_hours(minute)
        )

    def every_odd_hour(self, minute: int = 0):
        return self._set_expression(
            frequencies.every_odd_hour(minute)
        )

    def every_even_hour(self, minute: int = 0):
        return self._set_expression(
            frequencies.every_even_hour(minute)
        )

    # ------------------------------------------------------------------
    # Daily frequencies
    # ------------------------------------------------------------------

    def daily(self):
        return self._set_expression(
            frequencies.daily()
        )

    def daily_at(self, value: str | time):
        return self._set_expression(
            frequencies.daily_at(value)
        )

    def twice_daily(
        self,
        first_hour: int,
        second_hour: int,
    ):
        return self._set_expression(
            frequencies.twice_daily(
                first_hour,
                second_hour,
            )
        )

    def twice_daily_at(
        self,
        first_hour: int,
        second_hour: int,
        minute: int = 0,
    ):
        return self._set_expression(
            frequencies.twice_daily_at(
                first_hour,
                second_hour,
                minute,
            )
        )

    # ------------------------------------------------------------------
    # Weekly frequencies
    # ------------------------------------------------------------------

    def weekly(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.weekly(value)
        )

    def weekly_on(
        self,
        day: int,
        value: str | time = "00:00",
    ):
        return self._set_expression(
            frequencies.weekly_on(day, value)
        )

    def days_of_week(
        self,
        days: Sequence[int],
        value: str | time = "00:00",
    ):
        return self._set_expression(
            frequencies.days_of_week(days, value)
        )

    def weekdays(self, value: str | time | None = None):
        return self._restrict_days("1-5", value)

    def weekends(self, value: str | time | None = None):
        return self._restrict_days("0,6", value)

    def mondays(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.mondays(value)
        )

    def tuesdays(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.tuesdays(value)
        )

    def wednesdays(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.wednesdays(value)
        )

    def thursdays(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.thursdays(value)
        )

    def fridays(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.fridays(value)
        )

    def saturdays(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.saturdays(value)
        )

    def sundays(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.sundays(value)
        )

    def _restrict_days(
        self,
        days: str,
        value: str | time | None = None,
    ):
        """
        Restrict an existing daily-style cron expression
        to selected weekdays.

        When no frequency exists, use midnight.
        When a time is provided, create a new daily schedule.
        When a frequency exists, preserve its other fields.
        """

        if value is not None or self.expression is None:
            if days == "1-5":
                expression = frequencies.weekdays(
                    value or "00:00"
                )
            else:
                expression = frequencies.weekends(
                    value or "00:00"
                )

            return self._set_expression(expression)

        fields = self.expression.split()

        if len(fields) != 5:
            raise InvalidScheduleError(
                "Cannot modify an invalid cron expression."
            )

        if fields[4] != "*":
            raise InvalidScheduleError(
                "weekdays()/weekends() can only modify schedules "
                "whose cron weekday field is '*'."
            )

        fields[4] = days

        return self._set_expression(
            " ".join(fields)
        )

    # ------------------------------------------------------------------
    # Monthly frequencies
    # ------------------------------------------------------------------

    def monthly(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.monthly(value)
        )

    def monthly_on(
        self,
        day: int,
        value: str | time = "00:00",
    ):
        return self._set_expression(
            frequencies.monthly_on(day, value)
        )

    def twice_monthly(
        self,
        first: int = 1,
        second: int = 16,
        value: str | time = "00:00",
    ):
        return self._set_expression(
            frequencies.twice_monthly(
                first,
                second,
                value,
            )
        )

    def days_of_month(
        self,
        days: Sequence[int],
        value: str | time = "00:00",
    ):
        return self._set_expression(
            frequencies.days_of_month(days, value)
        )

    def last_day_of_month(
        self,
        value: str | time = "00:00",
    ):
        return self._set_expression(
            frequencies.last_day_of_month(value)
        )

    # ------------------------------------------------------------------
    # Quarterly frequencies
    # ------------------------------------------------------------------

    def quarterly(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.quarterly(value)
        )

    def quarterly_on(
        self,
        day: int = 1,
        value: str | time = "00:00",
    ):
        return self._set_expression(
            frequencies.quarterly_on(day, value)
        )

    # ------------------------------------------------------------------
    # Yearly frequencies
    # ------------------------------------------------------------------

    def yearly(self, value: str | time = "00:00"):
        return self._set_expression(
            frequencies.yearly(value)
        )

    def yearly_on(
        self,
        month: int = 1,
        day: int = 1,
        value: str | time = "00:00",
    ):
        return self._set_expression(
            frequencies.yearly_on(
                month,
                day,
                value,
            )
        )


    def at(self, value: str | time):
        return self.daily_at(value)

    # ------------------------------------------------------------------
    # Timezone
    # ------------------------------------------------------------------

    def timezone(self, name: str):
        from .timezone import get_timezone

        get_timezone(name)
        self.timezone_name = name

        return self

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------

    def name(self, value: str):
        if not isinstance(value, str) or not value.strip():
            raise InvalidScheduleError(
                "Schedule name must be a non-empty string."
            )

        self._name = value
        return self

    def description(self, value: str):
        self._description = value or ""
        return self

    def name_as(self, value: str):
        return self.name(value)

    def description_as(self, value: str):
        return self.description(value)

    # ------------------------------------------------------------------
    # Execution conditions
    # ------------------------------------------------------------------

    def when(self, condition: Callable[[], bool]):
        if not callable(condition):
            raise InvalidScheduleError(
                "when() expects a callable."
            )

        self.conditions.append(condition)
        return self

    def skip(self, condition: Callable[[], bool]):
        if not callable(condition):
            raise InvalidScheduleError(
                "skip() expects a callable."
            )

        self.skip_conditions.append(condition)
        return self

    # ------------------------------------------------------------------
    # Execution options
    # ------------------------------------------------------------------

    def on_queue(self, queue: str):
        if not isinstance(queue, str) or not queue.strip():
            raise InvalidScheduleError(
                "Queue name cannot be empty."
            )

        self.queue = queue
        return self

    def with_priority(self, priority: int):
        if type(priority) is not int:
            raise InvalidScheduleError(
                "Priority must be an integer."
            )

        self.priority = priority
        return self

    def with_payload(self, **payload: Any):
        self.payload.update(payload)
        return self

    # ------------------------------------------------------------------
    # Enable / Disable
    # ------------------------------------------------------------------

    def enable(self):
        self.is_enabled = True
        return self

    def disable(self):
        self.is_enabled = False
        return self

    def set_name(self, value: str):
        return self.name(value)

    def set_description(self, value: str):
        return self.description(value)

    # ------------------------------------------------------------------
    # Build definition
    # ------------------------------------------------------------------

    def build(self) -> TaskDefinition:
        if self.expression is None:
            raise InvalidScheduleError(
                f"Scheduled task {self.task_id!r} has no frequency. "
                "Add a frequency such as .daily()."
            )

        return TaskDefinition(
            task_id=self.task_id,
            schedule_type=self.schedule_type,
            schedule_target=self.schedule_target,
            target_ref=target_path(self.schedule_target, self.schedule_type),
            expression=self.expression,
            name=self._name,
            description=self._description,
            namespace=self.namespace,
            timezone=self.timezone_name,
            conditions=tuple(self.conditions),
            skip_conditions=tuple(self.skip_conditions),
            queue=self.queue,
            priority=self.priority,
            payload=self.payload,
            enabled=self.is_enabled,
        )
