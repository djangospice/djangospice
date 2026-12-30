
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMLAttributes(AttributeGroup):
    _id: str | None = None
    _css_class: str = ""
    _attrs: dict[str, Any] = field(default_factory=dict)

    def id(self, value: str | None) -> Self:
        self._id = value
        return self

    def add(self, *classes: str) -> Self:
        current = self._css_class.split()
        incoming = [
            item
            for chunk in classes
            if chunk
            for item in str(chunk).split()
        ]

        seen: set[str] = set()
        self._css_class = " ".join(
            item
            for item in current + incoming
            if not (item in seen or seen.add(item))
        )
        return self

    def css_class(self, value: str) -> Self:
        self._css_class = ""
        return self.add(value)

    def attr(self, name: str, value: Any) -> Self:
        self._attrs[name] = value
        return self

    def remove(self, name: str) -> Self:
        self._attrs.pop(name, None)

        if name == "id":
            self._id = None
        elif name == "class":
            self._css_class = ""

        return self

    def clear(self) -> Self:
        self._id = None
        self._css_class = ""
        self._attrs.clear()
        return self

    def to_dict(self) -> dict[str, Any]:
        data = dict(self._attrs)

        if self._id is not None:
            data["id"] = self._id

        if self._css_class:
            data["class"] = self._css_class

        return data
