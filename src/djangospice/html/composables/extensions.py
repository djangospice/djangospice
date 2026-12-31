
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMXExtensions(AttributeGroup):
    _ws: str | None = None
    _sse: str | None = None

    def ws(self, value: str | None) -> Self:
        self._ws = value
        return self

    def sse(self, value: str | None) -> Self:
        self._sse = value
        return self

    def clear(self) -> Self:
        self._ws = None
        self._sse = None
        return self

    def to_dict(self) -> dict[str, Any]:
        values = {
            "hx-ws": self._ws,
            "hx-sse": self._sse,
        }
        return {key: value for key, value in values.items() if value is not None}
