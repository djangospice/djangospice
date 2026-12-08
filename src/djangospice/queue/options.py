from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from djangospice.core.serializable import Serializable


@dataclass(frozen=True)
class DispatchOptions(Serializable):
    queue: str | None = None
    priority: int | None = None
    countdown: int | None = None
    eta: datetime | None = None
    expires: int | datetime | None = None

    def __post_init__(self):
        if self.countdown is not None and self.countdown < 0:
            raise ValueError("Countdown cannot be negative.")

        if self.priority is not None and self.priority < 0:
            raise ValueError("Priority cannot be negative.")

        if self.countdown is not None and self.eta is not None:
            raise ValueError(
                "Specify either countdown or eta, not both."
            )