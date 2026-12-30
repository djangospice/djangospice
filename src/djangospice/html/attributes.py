
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Self

from djangospice.core.serializable import Serializable

from .composables.html import HTMLAttributes
from .composables.events import HTMLEvents, HTMXEvents
from .composables.requests import HTMXRequests
from .composables.swapping import HTMXSwapping
from .composables.triggers import HTMXTriggers
from .composables.navigation import HTMXNavigation
from .composables.requestconfig import HTMXRequestConfig
from .composables.feedback import HTMXFeedback
from .composables.extensions import HTMXExtensions


@dataclass(slots=True)
class HTMXAttributes(Serializable):
    """Composable facade for standard HTML and HTMX attributes."""

    html: HTMLAttributes = field(default_factory=HTMLAttributes)
    events: HTMLEvents = field(default_factory=HTMLEvents)
    hx_events: HTMXEvents = field(default_factory=HTMXEvents)

    requests: HTMXRequests = field(default_factory=HTMXRequests)
    swapping: HTMXSwapping = field(default_factory=HTMXSwapping)
    triggers: HTMXTriggers = field(default_factory=HTMXTriggers)
    navigation: HTMXNavigation = field(default_factory=HTMXNavigation)
    requestconfig: HTMXRequestConfig = field(default_factory=HTMXRequestConfig)
    feedback: HTMXFeedback = field(default_factory=HTMXFeedback)
    extensions: HTMXExtensions = field(default_factory=HTMXExtensions)

    # --------------------------------------------------------------
    # Standard HTML delegation
    # --------------------------------------------------------------

    def id(self, value: str | None) -> Self:
        self.html.id(value)
        return self

    def add(self, *classes: str) -> Self:
        self.html.add(*classes)
        return self

    def css_class(self, value: str) -> Self:
        self.html.css_class(value)
        return self

    def attr(self, name: str, value: Any) -> Self:
        self.html.attr(name, value)
        return self

    # --------------------------------------------------------------
    # HTML events
    # --------------------------------------------------------------

    def event(self, name: str, handler: str) -> Self:
        self.events.event(name, handler)
        return self

    def onclick(self, handler: str) -> Self:
        return self.event("onclick", handler)

    def onsubmit(self, handler: str) -> Self:
        return self.event("onsubmit", handler)

    def onchange(self, handler: str) -> Self:
        return self.event("onchange", handler)

    def oninput(self, handler: str) -> Self:
        return self.event("oninput", handler)

    def onkeydown(self, handler: str) -> Self:
        return self.event("onkeydown", handler)

    def onkeyup(self, handler: str) -> Self:
        return self.event("onkeyup", handler)

    # --------------------------------------------------------------
    # HTMX events
    # --------------------------------------------------------------

    def hx_on(self, name: str, handler: str) -> Self:
        self.hx_events.on(name, handler)
        return self

    # --------------------------------------------------------------
    # Request delegation
    # --------------------------------------------------------------

    def request(self, method: str, url: str) -> Self:
        self.requests.request(method, url)
        return self

    def get(self, url: str) -> Self:
        return self.request("get", url)

    def post(self, url: str) -> Self:
        return self.request("post", url)

    def put(self, url: str) -> Self:
        return self.request("put", url)

    def patch(self, url: str) -> Self:
        return self.request("patch", url)

    def delete(self, url: str) -> Self:
        return self.request("delete", url)

    # --------------------------------------------------------------
    # HTMX configuration delegation
    # --------------------------------------------------------------

    def target(self, value: str | None) -> Self:
        self.swapping.target(value)
        return self

    def swap(self, value: str | None) -> Self:
        self.swapping.swap(value)
        return self

    def swap_oob(self, value: str | None) -> Self:
        self.swapping.swap_oob(value)
        return self

    def select(self, value: str | None) -> Self:
        self.swapping.select(value)
        return self

    def select_oob(self, value: str | None) -> Self:
        self.swapping.select_oob(value)
        return self

    def trigger(self, value: str | None) -> Self:
        self.triggers.trigger(value)
        return self

    def sync(self, value: str | None) -> Self:
        self.triggers.sync(value)
        return self

    def disable(self, value: bool | None = True) -> Self:
        self.triggers.disable(value)
        return self

    def disinherit(self, value: str | None) -> Self:
        self.triggers.disinherit(value)
        return self

    def push(self, value: bool | str | None = True) -> Self:
        self.navigation.push(value)
        return self

    def replace(self, value: bool | str | None = True) -> Self:
        self.navigation.replace(value)
        return self

    def boost(self, value: bool | None = True) -> Self:
        self.navigation.boost(value)
        return self

    def history(self, value: bool | None = True) -> Self:
        self.navigation.history(value)
        return self

    def history_elt(self, value: bool | None = True) -> Self:
        self.navigation.history_elt(value)
        return self

    def include(self, value: str | None) -> Self:
        self.requestconfig.include(value)
        return self

    def params(self, value: str | None) -> Self:
        self.requestconfig.params(value)
        return self

    def vals(self, raw_js_str: str | None = None, **kwargs: Any) -> Self:
        self.requestconfig.vals(raw_js_str, **kwargs)
        return self

    def headers(self, values: dict[str, Any] | str | None = None, **kwargs: Any) -> Self:
        self.requestconfig.headers(values, **kwargs)
        return self

    def encoding(self, value: str | None) -> Self:
        self.requestconfig.encoding(value)
        return self

    def ext(self, value: str | None) -> Self:
        self.requestconfig.ext(value)
        return self

    def indicator(self, value: str | None) -> Self:
        self.feedback.indicator(value)
        return self

    def disabled_elt(self, value: str | None) -> Self:
        self.feedback.disabled_elt(value)
        return self

    def confirm(self, value: str | None) -> Self:
        self.feedback.confirm(value)
        return self

    def prompt(self, value: str | None) -> Self:
        self.feedback.prompt(value)
        return self

    def preserve(self, value: bool | None = True) -> Self:
        self.feedback.preserve(value)
        return self

    def ws(self, value: str | None) -> Self:
        self.extensions.ws(value)
        return self

    def sse(self, value: str | None) -> Self:
        self.extensions.sse(value)
        return self

    # --------------------------------------------------------------
    # Generic configuration
    # --------------------------------------------------------------

    def configure(self, **kwargs: Any) -> Self:
        """Configure HTML and HTMX attributes through the facade."""
        for name, value in kwargs.items():
            if name == "css_class":
                self.add(value)
            elif name == "id":
                self.id(value)
            elif name in HTMLEvents.EVENTS or name.startswith("on"):
                self.event(name, value)
            elif name.startswith("hx_on_"):
                self.hx_on(name[6:].replace("_", ":"), value)
            elif name.startswith("hx_"):
                self._configure_htmx(name[3:], value)
            else:
                self.attr(name.replace("_", "-"), value)

        return self

    def _configure_htmx(self, name: str, value: Any) -> None:
        name = name.replace("_", "-")

        setters = {
            "target": self.target,
            "swap": self.swap,
            "swap-oob": self.swap_oob,
            "select": self.select,
            "select-oob": self.select_oob,
            "trigger": self.trigger,
            "sync": self.sync,
            "disable": self.disable,
            "disinherit": self.disinherit,
            "push-url": self.push,
            "replace-url": self.replace,
            "boost": self.boost,
            "history": self.history,
            "history-elt": self.history_elt,
            "include": self.include,
            "params": self.params,
            "encoding": self.encoding,
            "ext": self.ext,
            "indicator": self.indicator,
            "disabled-elt": self.disabled_elt,
            "confirm": self.confirm,
            "prompt": self.prompt,
            "preserve": self.preserve,
            "ws": self.ws,
            "sse": self.sse,
        }

        if name in setters:
            setters[name](value)
        elif name in {"get", "post", "put", "patch", "delete"}:
            self.request(name, value)
        elif name == "vals":
            self.vals(value) if isinstance(value, str) else self.vals(**value)
        elif name == "headers":
            self.headers(value) if isinstance(value, str) else self.headers(**value)
        else:
            self.attr(f"hx-{name}", value)

    # --------------------------------------------------------------
    # Serialization
    # --------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        groups = (
            self.html,
            self.events,
            self.hx_events,
            self.requests,
            self.swapping,
            self.triggers,
            self.navigation,
            self.requestconfig,
            self.feedback,
            self.extensions,
        )

        data: dict[str, Any] = {}

        for group in groups:
            data.update(group.to_dict())

        return data

    def clear(self) -> Self:
        for group in (
            self.html,
            self.events,
            self.hx_events,
            self.requests,
            self.swapping,
            self.triggers,
            self.navigation,
            self.requestconfig,
            self.feedback,
            self.extensions,
        ):
            group.clear()

        return self

    @classmethod
    def from_kwargs(cls, **kwargs: Any) -> Self:
        return cls().configure(**kwargs)

    def __bool__(self) -> bool:
        return bool(self.to_dict())
