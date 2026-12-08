class ScheduleError(Exception):
    """Base exception for the Djangospice scheduler."""


class InvalidScheduleError(ScheduleError, ValueError):
    """Raised when a schedule definition is invalid."""


class DuplicateScheduleError(ScheduleError):
    """Raised when a schedule identity is registered more than once."""


class ScheduleDiscoveryError(ScheduleError):
    """Raised when an application schedule module cannot be loaded."""


class ScheduleConditionError(ScheduleError):
    """Raised when a schedule condition fails during evaluation."""
