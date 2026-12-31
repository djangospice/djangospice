
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMXNavigation(AttributeGroup):
    _push_url: bool | str | None = None
    _replace_url: bool | str | None = None
    _boost: bool | None = None
    _history: bool | None = None
    _history_elt: bool | None = None

    def push(self, value: bool | str | None = True) -> Self:
        self._push_url = value
        return self

    def replace(self, value: bool | str | None = True) -> Self:
        self._replace_url = value
        return self

    def boost(self, value: bool | None = True) -> Self:
        self._boost = value
        return self

    def history(self, value: bool | None = True) -> Self:
        self._history = value
        return self

    def history_elt(self, value: bool | None = True) -> Self:
        self._history_elt = value
        return self

    def clear(self) -> Self:
        self._push_url = None
        self._replace_url = None
        self._boost = None
        self._history = None
        self._history_elt = None
        return self

    def to_dict(self) -> dict[str, Any]:
        values = {
            "hx-push-url": self._push_url,
            "hx-replace-url": self._replace_url,
            "hx-boost": self._boost,
            "hx-history": self._history,
            "hx-history-elt": self._history_elt,
        }

        return {
            key: str(value).lower() if isinstance(value, bool) else value
            for key, value in values.items()
            if value is not None
        }
