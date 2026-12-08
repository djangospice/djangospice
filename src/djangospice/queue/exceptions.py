class JobCancelled(Exception):
    """Raised when a job detects a cancellation request."""


class JobTimeout(Exception):
    """Base exception for job timeout handling."""


class IdempotencyConflict(Exception):
    """An idempotency key was reused for a different job payload."""

