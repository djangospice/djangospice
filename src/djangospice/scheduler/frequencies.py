
from calendar import monthrange
from collections.abc import Sequence
from datetime import time

from .exceptions import InvalidScheduleError
from .expressions import validate_cron


# Python weekday -> cron weekday.
# Python: Monday=0, Sunday=6.
# Cron:   Sunday=0, Monday=1, ..., Saturday=6.
_WEEKDAY_TO_CRON = {
    0: 1,
    1: 2,
    2: 3,
    3: 4,
    4: 5,
    5: 6,
    6: 0,
}


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _integer(value: int,*, minimum: int, maximum: int, name: str) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise InvalidScheduleError(
            f"{name} must be an integer between {minimum} and {maximum}."
        )

    return value


def _minute(value: int) -> int:
    return _integer(
        value,
        minimum=0,
        maximum=59,
        name="Minute",
    )


def _hour(value: int) -> int:
    return _integer(
        value,
        minimum=0,
        maximum=23,
        name="Hour",
    )


def _day(value: int) -> int:
    return _integer(
        value,
        minimum=1,
        maximum=31,
        name="Day of month",
    )


def _month(value: int) -> int:
    return _integer(
        value,
        minimum=1,
        maximum=12,
        name="Month",
    )


def _weekday(value: int) -> int:
    return _integer(
        value,
        minimum=0,
        maximum=6,
        name="Weekday (Monday=0, Sunday=6)",
    )


def _interval(value: int, *, maximum: int, name: str) -> int:
    return _integer(
        value,
        minimum=1,
        maximum=maximum,
        name=name,
    )


def _clock(value: str | time) -> tuple[int, int]:
    """
    Convert a time string or datetime.time into (hour, minute).

    Accepted:
        "08:30"
        "23:59"
        time(8, 30)

    Seconds, microseconds and timezone-aware values are rejected.
    """

    if isinstance(value, time):
        parsed = value

    elif isinstance(value, str):
        try:
            parsed = time.fromisoformat(value)
        except ValueError as exc:
            raise InvalidScheduleError(
                f"Invalid time: {value!r}; expected HH:MM."
            ) from exc

    else:
        raise InvalidScheduleError(
            "Time must be a 'HH:MM' string or datetime.time."
        )

    if (
        parsed.second
        or parsed.microsecond
        or parsed.tzinfo is not None
    ):
        raise InvalidScheduleError(
            "Schedule times must use HH:MM without seconds or timezone."
        )

    return parsed.hour, parsed.minute


def _hours(first: int, second: int) -> tuple[int, int]:
    first = _hour(first)
    second = _hour(second)

    if first == second:
        raise InvalidScheduleError(
            "Two different hours are required."
        )

    return first, second


def _calendar_date(month: int, day: int) -> None:
    """
    Validate a month/day combination.

    Uses leap year 2000 so February 29 remains valid
    for yearly schedules.
    """

    month = _month(month)
    day = _day(day)

    maximum_day = monthrange(2000, month)[1]

    if day > maximum_day:
        raise InvalidScheduleError(
            f"Day {day} is invalid for month {month}."
        )


def _days(values: Sequence[int], *, minimum: int, maximum: int, name: str) -> tuple[int, ...]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise InvalidScheduleError(
            f"{name} must be a sequence of integers."
        )

    if not values:
        raise InvalidScheduleError(
            f"At least one {name.lower()} must be provided."
        )

    result = tuple(
        sorted({
            _integer(
                value,
                minimum=minimum,
                maximum=maximum,
                name=name,
            )
            for value in values
        })
    )

    return result


def _expression(expression: str) -> str:
    """
    Validate and normalize a five-field cron expression.
    """

    if not isinstance(expression, str):
        raise InvalidScheduleError(
            "Cron expression must be a string."
        )

    return validate_cron(expression)


def _at(hour: int, minute: int) -> str:
    return _expression(f"{minute} {hour} * * *")


# ---------------------------------------------------------------------------
# Minute frequencies
# ---------------------------------------------------------------------------

def every_minute() -> str:
    """Run every minute."""
    return "* * * * *"


def every_minutes(interval: int) -> str:
    """Run every N minutes."""
    interval = _interval(
        interval,
        maximum=59,
        name="Minute interval",
    )

    return _expression(f"*/{interval} * * * *")


def every_two_minutes() -> str:
    return every_minutes(2)


def every_three_minutes() -> str:
    return every_minutes(3)


def every_four_minutes() -> str:
    return every_minutes(4)


def every_five_minutes() -> str:
    return every_minutes(5)


def every_ten_minutes() -> str:
    return every_minutes(10)


def every_fifteen_minutes() -> str:
    return every_minutes(15)


def every_thirty_minutes() -> str:
    return every_minutes(30)


# ---------------------------------------------------------------------------
# Hourly frequencies
# ---------------------------------------------------------------------------

def hourly() -> str:
    """Run at the beginning of every hour."""
    return hourly_at(0)


def hourly_at(minute: int = 0) -> str:
    """Run every hour at a specified minute."""
    minute = _minute(minute)

    return _expression(f"{minute} * * * *")


def every_hours(interval: int, minute: int = 0) -> str:
    """Run every N hours at a specified minute."""
    interval = _interval(
        interval,
        maximum=23,
        name="Hour interval",
    )
    minute = _minute(minute)

    return _expression(f"{minute} */{interval} * * *")


def every_two_hours(minute: int = 0) -> str:
    return every_hours(2, minute)


def every_three_hours(minute: int = 0) -> str:
    return every_hours(3, minute)


def every_four_hours(minute: int = 0) -> str:
    return every_hours(4, minute)


def every_six_hours(minute: int = 0) -> str:
    return every_hours(6, minute)


def every_odd_hour(minute: int = 0) -> str:
    """Run at 01:00, 03:00, 05:00, etc."""
    minute = _minute(minute)

    return _expression(f"{minute} 1-23/2 * * *")


def every_even_hour(minute: int = 0) -> str:
    """Run at 00:00, 02:00, 04:00, etc."""
    minute = _minute(minute)

    return _expression(f"{minute} 0-22/2 * * *")


# ---------------------------------------------------------------------------
# Daily frequencies
# ---------------------------------------------------------------------------

def daily(value: str | time = "00:00") -> str:
    """Run every day at midnight by default."""
    return daily_at(value)


def daily_at(value: str | time = "00:00") -> str:
    """Run every day at a specified time."""
    hour, minute = _clock(value)

    return _at(hour, minute)


def twice_daily(first_hour: int, second_hour: int) -> str:
    """Run twice daily at the specified hours."""
    return twice_daily_at(first_hour, second_hour)


def twice_daily_at(first_hour: int, second_hour: int, minute: int = 0) -> str:
    """Run twice daily at specified hours and minute."""
    first_hour, second_hour = _hours(
        first_hour,
        second_hour,
    )
    minute = _minute(minute)

    return _expression(
        f"{minute} {first_hour},{second_hour} * * *"
    )


# ---------------------------------------------------------------------------
# Weekly frequencies
# ---------------------------------------------------------------------------

def weekly(value: str | time = "00:00") -> str:
    """Run every Sunday."""
    return weekly_on(6, value)


def weekly_on(day: int, value: str | time = "00:00") -> str:
    """
    Run on a specified weekday.

    Weekday convention:
        0 = Monday
        1 = Tuesday
        2 = Wednesday
        3 = Thursday
        4 = Friday
        5 = Saturday
        6 = Sunday
    """

    day = _weekday(day)
    hour, minute = _clock(value)

    cron_day = _WEEKDAY_TO_CRON[day]

    return _expression(
        f"{minute} {hour} * * {cron_day}"
    )


def days_of_week(days: Sequence[int], value: str | time = "00:00") -> str:
    """Run on selected weekdays."""
    validated = _days(
        days,
        minimum=0,
        maximum=6,
        name="Weekdays",
    )

    hour, minute = _clock(value)

    cron_days = sorted(
        _WEEKDAY_TO_CRON[day]
        for day in validated
    )

    expression = ",".join(map(str, cron_days))

    return _expression(
        f"{minute} {hour} * * {expression}"
    )


def weekdays(value: str | time = "00:00") -> str:
    """Run Monday through Friday."""
    return days_of_week((0, 1, 2, 3, 4), value)


def weekends(value: str | time = "00:00") -> str:
    """Run Saturday and Sunday."""
    return days_of_week((5, 6), value)


def mondays(value: str | time = "00:00") -> str:
    return weekly_on(0, value)


def tuesdays(value: str | time = "00:00") -> str:
    return weekly_on(1, value)


def wednesdays(value: str | time = "00:00") -> str:
    return weekly_on(2, value)


def thursdays(value: str | time = "00:00") -> str:
    return weekly_on(3, value)


def fridays(value: str | time = "00:00") -> str:
    return weekly_on(4, value)


def saturdays(value: str | time = "00:00") -> str:
    return weekly_on(5, value)


def sundays(value: str | time = "00:00") -> str:
    return weekly_on(6, value)


# ---------------------------------------------------------------------------
# Monthly frequencies
# ---------------------------------------------------------------------------

def monthly(value: str | time = "00:00") -> str:
    """Run on the first day of every month."""
    return monthly_on(1, value)


def monthly_on(day: int, value: str | time = "00:00") -> str:
    """Run on a specified day of every month."""
    day = _day(day)
    hour, minute = _clock(value)

    return _expression(
        f"{minute} {hour} {day} * *"
    )


def twice_monthly(first: int = 1, second: int = 16, value: str | time = "00:00") -> str:
    """Run twice per month on two specified days."""
    first = _day(first)
    second = _day(second)

    if first == second:
        raise InvalidScheduleError(
            "twice_monthly requires two different days."
        )

    hour, minute = _clock(value)

    return _expression(
        f"{minute} {hour} {first},{second} * *"
    )


def days_of_month(days: Sequence[int], value: str | time = "00:00") -> str:
    """Run on selected days of every month."""
    validated = _days(
        days,
        minimum=1,
        maximum=31,
        name="Days of month",
    )

    hour, minute = _clock(value)

    expression = ",".join(map(str, validated))

    return _expression(
        f"{minute} {hour} {expression} * *"
    )


def last_day_of_month(value: str | time = "00:00") -> str:
    """
    Run on the last calendar day of every month.
    """
    hour, minute = _clock(value)

    return _expression(
        f"{minute} {hour} L * *"
    )


# ---------------------------------------------------------------------------
# Quarterly frequencies
# ---------------------------------------------------------------------------

def quarterly(value: str | time = "00:00") -> str:
    """Run on the first day of January, April, July and October."""
    return quarterly_on(1, value)


def quarterly_on(day: int = 1,value: str | time = "00:00") -> str:
    """Run on a specified day of each calendar quarter."""
    day = _day(day)
    hour, minute = _clock(value)

    return _expression(
        f"{minute} {hour} {day} 1,4,7,10 *"
    )


# ---------------------------------------------------------------------------
# Yearly frequencies
# ---------------------------------------------------------------------------

def yearly(value: str | time = "00:00") -> str:
    """Run every January 1."""
    return yearly_on(1, 1, value)


def yearly_on(month: int = 1, day: int = 1, value: str | time = "00:00") -> str:
    """Run annually on a specified month and day."""
    month = _month(month)
    day = _day(day)

    _calendar_date(month, day)

    hour, minute = _clock(value)

    return _expression(
        f"{minute} {hour} {day} {month} *"
    )


# ---------------------------------------------------------------------------
# Custom frequencies
# ---------------------------------------------------------------------------

def cron(expression: str) -> str:
    """Use a custom five-field cron expression."""
    return _expression(expression)
