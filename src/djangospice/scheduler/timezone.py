from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .exceptions import InvalidScheduleError


def get_timezone(name: str | None) -> ZoneInfo:
    """Return a validated IANA timezone. None means the Django default timezone."""
    if not name:
        from django.utils import timezone

        return timezone.get_default_timezone()
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as exc:
        raise InvalidScheduleError(f"Unknown timezone: {name!r}") from exc
