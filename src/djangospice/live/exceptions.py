class LiveError(Exception):
    """Base exception for Djangospice Live."""


class ComponentNotFound(LiveError):
    pass


class SnapshotError(Exception):
    """Base exception for Live snapshot errors."""


class InvalidSnapshot(SnapshotError):
    """Raised when a snapshot is invalid or has been tampered with."""


class ExpiredSnapshot(SnapshotError):
    """Raised when a snapshot has expired."""


class SnapshotIdentityMismatch(SnapshotError):
    """Raised when a snapshot belongs to another component or user."""


class LiveRequestError(ValueError):
    """Raised when a Live interaction payload is invalid."""
