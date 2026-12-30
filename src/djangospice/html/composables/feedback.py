
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMXFeedback(AttributeGroup):
    _indicator: str | None = None
    _disabled_elt: str | None = None
    _confirm: str | None = None
    _prompt: str | None = None
    _preserve: bool | None = None

    def indicator(self, value: str | None) -> Self:
        self._indicator = value
        return self

    def disabled_elt(self, value: str | None) -> Self:
        self._disabled_elt = value
        return self

    def confirm(self, value: str | None) -> Self:
        self._confirm = value
        return self

    def prompt(self, value: str | None) -> Self:
        self._prompt = value
        return self

    def preserve(self, value: bool | None = True) -> Self:
        self._preserve = value
        return self

    def clear(self) -> Self:
        self._indicator = None
        self._disabled_elt = None
        self._confirm = None
        self._prompt = None
        self._preserve = None
        return self

    def to_dict(self) -> dict[str, Any]:
        values = {
            "hx-indicator": self._indicator,
            "hx-disabled-elt": self._disabled_elt,
            "hx-confirm": self._confirm,
            "hx-prompt": self._prompt,
            "hx-preserve": self._preserve,
        }

        return {
            key: str(value).lower() if isinstance(value, bool) else value
            for key, value in values.items()
            if value is not None
        }
