from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .definition import TaskDefinition


@dataclass(frozen=True)
class DispatchContext:
    """
    Context describing one scheduled task occurrence.

    The occurrence key identifies the scheduled occurrence. It is
    metadata for scheduler-level tracking and is not a Jobs idempotency key.
    """

    occurrence_key: str
    scheduled_at: datetime
    task_key: str
    task_id: str
    namespace: str
    schedule_type: str

    @classmethod
    def for_occurrence(cls, definition: TaskDefinition, scheduled_at: datetime) -> "DispatchContext":

        if scheduled_at.tzinfo is None:
            raise ValueError(
                "scheduled_at must be timezone-aware."
            )

        utc_time = scheduled_at.astimezone(timezone.utc)

        # Phase 1 uses five-field cron expressions with minute precision.
        occurrence_time = utc_time.replace(
            second=0,
            microsecond=0,
        )

        identity = (
            f"{definition.key}:"
            f"{occurrence_time.isoformat()}"
        )

        occurrence_key = hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()

        return cls(
            occurrence_key=occurrence_key,
            scheduled_at=occurrence_time,
            task_key=definition.key,
            task_id=definition.task_id,
            namespace=definition.namespace,
            schedule_type=definition.schedule_type,
        )


@dataclass
class DispatchResult:
    """Result of dispatching a scheduled task."""

    task_key: str
    occurrence_key: str
    dispatched: bool
    handle: Any = None
    reason: str = "dispatched"


@dataclass
class DispatchFailure:
    """Represents a scheduled task dispatch failure."""

    task_key: str
    occurrence_key: str | None
    exception: Exception


@dataclass
class DispatchReport:
    """Summary of one scheduler dispatch cycle."""

    evaluated_at: datetime
    evaluated: int = 0
    due: int = 0
    dispatched: int = 0
    skipped: int = 0
    failures: list[DispatchFailure] = field(default_factory=list)
    results: list[DispatchResult] = field(default_factory=list)

    @property
    def failed(self) -> int:
        return len(self.failures)

    @property
    def successful(self) -> int:
        return self.dispatched
