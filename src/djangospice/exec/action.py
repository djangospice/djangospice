from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Literal
from functools import cached_property
from django.utils.safestring import SafeString
from djangospice.core.collection import Collection
from djangospice.core.serializable import Serializable
from djangospice.html.attributes import HTMXAttributes
from djangospice.html.renderer import AttributeRenderer

from .conf import ActionStyle, ACTION_STYLES


@dataclass(frozen=True, slots=True, init=False)
class Action(Serializable):
    """Serializable representation of an executable action."""

    name: str
    url: str | None

    # Presentation
    label: str | None
    icon: str | None
    style: ActionStyle

    # Classification
    group: str | None

    # Behavior
    method: Literal["get", "post"]

    # Ordering and visibility
    order: int
    visible: bool
    perms: tuple[str, ...]

    # Semantic styling
    is_danger: bool
    is_primary: bool

    # Runtime state
    status: str

    # Additional attribute configuration
    extra_attrs: dict[str, Any]

    def __init__(
        self,
        name: str,
        url: str | None = None,
        label: str | None = None,
        icon: str | None = None,
        style: ActionStyle = "primary",
        group: str | None = None,
        method: Literal["get", "post"] = "get",
        order: int = 1,
        visible: bool = True,
        perms: tuple[str, ...] = (),
        is_danger: bool = False,
        is_primary: bool = False,
        status: str = "pending",
        **extra_attrs: Any,
    ) -> None:
        method = method.lower()

        if method not in {"get", "post"}:
            raise ValueError(f"Unsupported action method: {method}")

        if style not in ACTION_STYLES:
            raise ValueError(f"Invalid action style: {style}")

        if label is None:
            label = name.replace("_", " ").replace("-", " ").title()

        values = {
            "name": name,
            "url": url,
            "label": label,
            "icon": icon,
            "style": style,
            "group": group,
            "method": method,
            "order": order,
            "visible": visible,
            "perms": tuple(perms),
            "is_danger": is_danger,
            "is_primary": is_primary,
            "status": status,
            "extra_attrs": deepcopy(extra_attrs),
        }

        for key, value in values.items():
            object.__setattr__(self, key, value)

    @property
    def attributes(self) -> HTMXAttributes:
        """Return the configured HTML and HTMX attributes."""
        return HTMXAttributes().from_kwargs(**deepcopy(self.extra_attrs))

    @property
    def attrs(self) -> SafeString:
        """Return rendered HTML attributes."""
        return AttributeRenderer.render(self.attributes.to_dict())
        
   

@dataclass(frozen=True, slots=True)
class PostAction(Action):
    method: Literal["post"] = field(
        default="post",
        init=False,
    )


@dataclass(frozen=True, slots=True)
class GetAction(Action):
    method: Literal["get"] = field(
        default="get",
        init=False,
    )


class Actions(Collection[Action]):
    """
    Immutable collection of widget actions.

    Provides fast lookup by name and efficient grouping for rendering.
    """

    @cached_property
    def _map(self) -> dict[str, Action]:
        return {
            action.name: action
            for action in self._items
        }

    # ------------------------------------------------------------------
    # Access
    # ------------------------------------------------------------------

    def get(self, name: str) -> Action | None:
        return self._map.get(name)

    def require(self, name: str) -> Action:
        try:
            return self._map[name]
        except KeyError:
            raise KeyError(
                f"Unknown action '{name}'"
            ) from None
