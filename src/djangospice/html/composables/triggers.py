
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMXTriggers(AttributeGroup):
    _trigger: str | None = None
    _sync: str | None = None
    _disable: bool | None = None
    _disinherit: str | None = None

    def trigger(self, value: str | None) -> Self:
        self._trigger = value
        return self

    def sync(self, value: str | None) -> Self:
        self._sync = value
        return self

    def disable(self, value: bool | None = True) -> Self:
        self._disable = value
        return self

    def disinherit(self, value: str | None) -> Self:
        self._disinherit = value
        return self

    def clear(self) -> Self:
        self._trigger = None
        self._sync = None
        self._disable = None
        self._disinherit = None
        return self

    def to_dict(self) -> dict[str, Any]:
        values = {
            "hx-trigger": self._trigger,
            "hx-sync": self._sync,
            "hx-disable": self._disable,
            "hx-disinherit": self._disinherit,
        }

        return {
            key: str(value).lower() if isinstance(value, bool) else value
            for key, value in values.items()
            if value is not None
        }
