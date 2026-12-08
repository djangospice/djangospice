from datetime import datetime

from croniter import croniter

from .exceptions import InvalidScheduleError


def validate_cron(expression: str) -> str:
    """Validate and normalize a five-field cron expression."""
    if not isinstance(expression, str) or not expression.strip():
        raise InvalidScheduleError("A cron expression must be a non-empty string.")
    expression = " ".join(expression.split())
    if len(expression.split()) != 5:
        raise InvalidScheduleError(
            "Djangospice Phase 1 supports five-field cron expressions "
            "(minute hour day month weekday)."
        )
    if not croniter.is_valid(expression):
        raise InvalidScheduleError(f"Invalid cron expression: {expression!r}")
    return expression


def is_due(expression: str, moment: datetime) -> bool:
    """Return whether a five-field expression matches the supplied local time."""
    expression = validate_cron(expression)
    if moment.tzinfo is None:
        raise InvalidScheduleError("Schedule evaluation requires an aware datetime.")
    moment = moment.replace(second=0, microsecond=0)
    return bool(croniter.match(expression, moment))
