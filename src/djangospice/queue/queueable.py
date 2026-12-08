import uuid

from typing import Any, ClassVar
from datetime import datetime

from django.apps import apps

from djangospice.core.serializable import Serializable

from .enums import JobStatus


class Queueable(Serializable):
    """
    Base class for executable queueable units.

    Provides execution identity, queueable identification,
    progress tracking, retry configuration and cancellation checks.
    """

    queue: ClassVar[str] = "djangospice_queue"

    # Queueable configuration
    name: ClassVar[str | None] = None
    priority: ClassVar[int | None] = None
    countdown: ClassVar[int | None] = None
    eta : ClassVar[datetime | None] = None

    retry_on: ClassVar[tuple[type[Exception], ...]] = (Exception,)
    max_retries: ClassVar[int] = 3
    retry_backoff: ClassVar[int] = 60
    retry_jitter: ClassVar[int] = 1

    time_limit: ClassVar[int] = 60
    soft_time_limit: ClassVar[int] = 60


    def __init__(self, *, user_id: str | None = None):
        self.id = str(uuid.uuid4())
        self.user_id = user_id
        self.key = None
        self.status = JobStatus.PENDING
        self.current = 0
        self.total = 0

    @classmethod
    def get_name(cls) -> str:
        """
        Return the canonical queueable name.

        Explicit names take precedence over automatic resolution.
        """

        explicit_name = cls.__dict__.get("name")

        if explicit_name:
            return explicit_name

        app_config = apps.get_containing_app_config(cls.__module__)

        if app_config is not None:
            app_label = app_config.label
        else:
            app_label = cls.__module__.split(".", 1)[0]

        return f"{app_label}.{cls.__name__}"

    @property
    def identifier(self) -> str:
        """Canonical queueable identifier."""
        return type(self).get_name()

    @property
    def scope(self) -> str:
        """Logical execution scope."""
        return self.identifier

    # ------------------------------------------------------------------
    # Progress
    # ------------------------------------------------------------------

    @property
    def percent(self) -> float:
        """Execution progress percentage."""

        if not self.total:
            return 0.0

        return round((self.current / self.total) * 100, 2)

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def handle(self) -> Any:
        """Execute the queueable unit."""

        raise NotImplementedError(
            "Queueables must implement their own handle() method."
        )

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def to_status(self) -> dict[str, Any]:
        """Return a serializable execution status representation."""

        return {
            "id": self.id,
            "name": self.identifier,
            "status": str(self.status),
            "current": self.current,
            "total": self.total,
            "percent": self.percent,
        }

    # ------------------------------------------------------------------
    # Cancellation
    # ------------------------------------------------------------------

    def check_cancelled(self) -> None:
        """Raise JobCancelled when cancellation has been requested."""

        from .exceptions import JobCancelled
        from .persistence import JobPersistence

        if JobPersistence.is_cancelled(execution_id=self.id):
            raise JobCancelled(f"Job {self.id} has been cancelled.")


    def dispatch(self):
        from .queue import Queue
        Queue.push(self)