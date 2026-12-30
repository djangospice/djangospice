
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMXSwapping(AttributeGroup):
    _target: str | None = None
    _swap: str | None = None
    _swap_oob: str | None = None
    _select: str | None = None
    _select_oob: str | None = None

    def target(self, value: str | None) -> Self:
        self._target = value
        return self

    def swap(self, value: str | None) -> Self:
        self._swap = value
        return self

    def swap_oob(self, value: str | None) -> Self:
        self._swap_oob = value
        return self

    def select(self, value: str | None) -> Self:
        self._select = value
        return self

    def select_oob(self, value: str | None) -> Self:
        self._select_oob = value
        return self

    def clear(self) -> Self:
        self._target = None
        self._swap = None
        self._swap_oob = None
        self._select = None
        self._select_oob = None
        return self

    def to_dict(self) -> dict[str, Any]:
        values = {
            "hx-target": self._target,
            "hx-swap": self._swap,
            "hx-swap-oob": self._swap_oob,
            "hx-select": self._select,
            "hx-select-oob": self._select_oob,
        }
        return {key: value for key, value in values.items() if value is not None}
