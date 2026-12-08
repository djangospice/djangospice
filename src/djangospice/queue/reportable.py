from __future__ import annotations

from typing import Any

from .context import active_reporter

class Reportable:
    """Mixin providing progress reporting and cancellation checks."""

    def progress(self, current: int, total: int, message: str = "", **extra: Any) -> None:
        reporter = active_reporter.get()

        if reporter is None:
            return

        reporter.progress(
            job=self,
            current=current,
            total=total,
            message=message,
            **extra,
        )
