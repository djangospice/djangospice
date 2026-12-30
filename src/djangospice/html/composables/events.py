
from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMLEvents(AttributeGroup):
    """Standard HTML event-handler attributes."""

    _events: dict[str, str] = field(default_factory=dict)

    EVENTS: ClassVar[frozenset[str]] = frozenset({
        "onclick", "ondblclick",
        "onchange", "oninput", "onsubmit", "onreset",
        "onfocus", "onblur", "oninvalid", "onselect",
        "onkeydown", "onkeypress", "onkeyup",
        "onmousedown", "onmouseup", "onmousemove",
        "onmouseover", "onmouseout", "onmouseenter",
        "onmouseleave", "onwheel",
        "ondrag", "ondragstart", "ondragend",
        "ondragenter", "ondragleave", "ondragover", "ondrop",
        "oncopy", "oncut", "onpaste",
        "onload", "onerror", "onresize", "onscroll",
        "onanimationstart", "onanimationend",
        "onanimationiteration", "ontransitionend",
        "onplay", "onpause", "onended", "ontimeupdate",
        "onvolumechange", "oncanplay", "onwaiting",
        "ontoggle", "onclose", "oncancel",
    })

    def event(self, name: str, handler: str) -> Self:
        name = name.lower()

        if not name.startswith("on"):
            name = f"on{name}"

        if name not in self.EVENTS:
            raise ValueError(f"Unsupported HTML event: {name}")

        self._events[name] = handler
        return self

    def remove(self, name: str) -> Self:
        name = name.lower()
        if not name.startswith("on"):
            name = f"on{name}"
        self._events.pop(name, None)
        return self

    def clear(self) -> Self:
        self._events.clear()
        return self

    def to_dict(self) -> dict[str, str]:
        return dict(self._events)


@dataclass(slots=True)
class HTMXEvents(AttributeGroup):
    """HTMX-specific event-handler attributes."""

    _events: dict[str, str] = field(default_factory=dict)

    def on(self, name: str, handler: str) -> Self:
        self._events[name] = handler
        return self

    def remove(self, name: str) -> Self:
        self._events.pop(name, None)
        return self

    def clear(self) -> Self:
        self._events.clear()
        return self

    def to_dict(self) -> dict[str, str]:
        return {
            f"hx-on:{name}": handler
            for name, handler in self._events.items()
        }
