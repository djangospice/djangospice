from __future__ import annotations

from copy import copy, deepcopy
from dataclasses import dataclass
from functools import cached_property
from typing import Any, ClassVar, Literal

from django.utils.safestring import SafeString

from djangospice.core.collection import Collection
from djangospice.core.serializable import Serializable
from djangospice.exec.url import URL
from djangospice.html.attributes import HTMXAttributes
from djangospice.html.renderer import AttributeRenderer

from .conf import ActionStyle, ACTION_STYLES


HTTPMethod = Literal["get", "post"]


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
    method: HTTPMethod

    # Ordering and visibility
    order: int
    visible: bool
    permissions: tuple[str, ...]

    # Semantic styling
    is_danger: bool
    is_primary: bool

    # Runtime state
    status: str

    # Additional attributes
    extra_attrs: dict[str, Any]

    callback: str | None
    params: dict[str, Any] | None

    url_attribute: ClassVar[str | None] = None
    element: ClassVar[str] = "button"
    

    def __init__(
        self,
        name: str,
        url: str | None = None,
        callback: str | None = None,
        params: dict[str, Any] | None = None,
        label: str | None = None,
        icon: str | None = None,
        style: ActionStyle = "primary",
        group: str | None = None,
        method: HTTPMethod = "get",
        order: int = 1,
        visible: bool = True,
        permissions: tuple[str, ...] = (),
        is_danger: bool = False,
        is_primary: bool = False,
        status: str = "pending",
        **extra_attrs: Any,
    ) -> None:
        method = method.lower()

        if method not in {"get", "post"}:
            raise ValueError(f"Unsupported action method: {method}")

        if url is not None and callback is not None:
            raise ValueError("An action cannot define both url and callback.")

        if style not in ACTION_STYLES:
            raise ValueError(f"Invalid action style: {style}")

        if label is None:
            label = name.replace("_", " ").replace("-", " ").title()
            

        # Resolve URL parameters.
        if url is not None and params:
            url = URL(**params).resolve(url)

        # Build element-specific attributes.
        attrs = deepcopy(extra_attrs)

        attribute = self.get_url_attribute(method)

        if url is not None and attribute is not None:
            attrs[attribute] = url

        values = {
            "name": name,
            "url": url,
            "callback": callback,
            "params": deepcopy(params),
            "label": label,
            "icon": icon,
            "style": style,
            "group": group,
            "method": method,
            "order": order,
            "visible": visible,
            "permissions": tuple(permissions),
            "is_danger": is_danger,
            "is_primary": is_primary,
            "status": status,
            "extra_attrs": attrs,
        }

        for key, value in values.items():
            object.__setattr__(self, key, value)

    def with_changes(self, **changes: Any) -> Action:
        """Return a copy of this action with selected values changed."""

        action = copy(self)

        for name, value in changes.items():
            if not hasattr(self, name):
                raise AttributeError(
                    f"{type(self).__name__} has no attribute '{name}'."
                )

            if name == "extra_attrs":
                value = deepcopy(value)

            object.__setattr__(action, name, value)

        return action

    def get_url_attribute(self, method: str) -> str | None:
        """Return the HTML attribute used for the action URL."""
        return self.url_attribute

    @property
    def html_element(self) -> str:
        """Return the HTML element used to render this action."""
        return self.element

    @property
    def attributes(self) -> HTMXAttributes:
        """Return configured HTML and HTMX attributes."""
        return HTMXAttributes().from_kwargs(
            **deepcopy(self.extra_attrs)
        )

    @property
    def attrs(self) -> SafeString:
        """Return rendered HTML attributes."""
        return AttributeRenderer.render(
            self.attributes.to_dict()
        )


# ---------------------------------------------------------------------
# HTML actions
# ---------------------------------------------------------------------

class Link(Action):
    """Normal HTML anchor action."""
    
    element: ClassVar[str] = "a"
    url_attribute: ClassVar[str] = "href"


class Button(Action):
    """HTML button supporting HTMX requests."""

    element: ClassVar[str] = "button"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("type", "button")
        super().__init__(*args, **kwargs)

    def get_url_attribute(self, method: str) -> str:
        return f"hx-{method}"


# ---------------------------------------------------------------------
# HTTP actions
# ---------------------------------------------------------------------

class Get(Button):
    """Button that performs an HTMX GET request."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["method"] = "get"
        super().__init__(*args, **kwargs)


class Post(Button):
    """Button that performs an HTMX POST request."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["method"] = "post"
        super().__init__(*args, **kwargs)



class Actions(Collection[Action]):
    """
    Immutable collection of actions.

    Provides lookup and filtering by action name and group.
    """

    @cached_property
    def _map(self) -> dict[str, Action]:
        return {
            action.name: action
            for action in self._items
        }

    def get(self, name: str) -> Action | None:
        return self._map.get(name)

    def require(self, name: str) -> Action:
        try:
            return self._map[name]
        except KeyError:
            raise KeyError(
                f"Unknown action '{name}'"
            ) from None

    def filter(self, **criteria: Any) -> Actions:
        """Return actions matching the supplied criteria."""
        return Actions(
            action
            for action in self._items
            if all(
                getattr(action, key) == value
                for key, value in criteria.items()
            )
        )

    def visible(self) -> Actions:
        """Return visible actions."""
        return Actions(
            action
            for action in self._items
            if action.visible
        )

    def group(self, name: str) -> Actions:
        """Return actions belonging to a group."""
        return self.filter(group=name)

    def ordered(self) -> Actions:
        """Return actions ordered by their configured order."""
        return Actions(
            sorted(self._items, key=lambda action: action.order)
        )