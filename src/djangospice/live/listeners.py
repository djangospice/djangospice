
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar, Token
from fnmatch import fnmatchcase
from inspect import getattr_static
from threading import RLock
from typing import Any, Iterator
from weakref import WeakKeyDictionary

from djangospice.events.bus import EventBus
from djangospice.events.event import Event
from djangospice.events.listener import EventListener

from .decorators import get_metadata


_active_component: ContextVar[Any | None] = ContextVar(
    "djangospice_live_component",
    default=None,
)

_adapters: WeakKeyDictionary[type, type[EventListener]] = (
    WeakKeyDictionary()
)

_lock = RLock()


@contextmanager
def activate_live_component(component: Any) -> Iterator[None]:
    """
    Make a Live component available to event listener adapters
    during the current execution context.

    The previous context is restored when execution completes.
    """
    token: Token = _active_component.set(component)

    try:
        yield
    finally:
        _active_component.reset(token)


def get_active_component() -> Any | None:
    """Return the currently active Live component."""
    return _active_component.get()


def _event_name(event: Event | str) -> str:
    if isinstance(event, Event):
        return event.name

    if isinstance(event, str):
        return event

    raise TypeError(
        "Live event listeners expect an Event instance or event name."
    )


def _get_listener_bindings(
    component_cls: type,
) -> dict[str, list[str]]:
    """
    Discover methods decorated with @listen.

    Returns:
        {
            "user.created": ["refresh_users"],
            "order.*": ["refresh_orders"],
        }
    """
    bindings: dict[str, list[str]] = {}

    # Walk the MRO so inherited Live listeners are also discovered.
    for base in reversed(component_cls.__mro__):
        for method_name, member in vars(base).items():
            target = getattr(member, "func", member)
            metadata = get_metadata(target)

            if not metadata:
                continue

            events = metadata.get("listeners", ())

            if isinstance(events, (str, type)):
                events = (events,)

            for event in events:
                if isinstance(event, type) and issubclass(event, Event):
                    event_name = event.name
                elif isinstance(event, str):
                    event_name = event.strip()
                else:
                    raise TypeError(
                        f"Invalid event declaration on "
                        f"{component_cls.__name__}.{method_name}."
                    )

                if not event_name:
                    raise ValueError("Event name cannot be empty.")

                methods = bindings.setdefault(event_name, [])

                if method_name not in methods:
                    methods.append(method_name)

    return bindings


def _invoke_listener(
    component: Any,
    method_name: str,
    *args: Any,
    **kwargs: Any,
) -> Any:
    """
    Invoke a Live listener method.

    Executable Method descriptors expose their underlying function
    through `.func`. Calling that function directly avoids the
    descriptor's URL-oriented instance access behaviour.
    """
    member = getattr_static(type(component), method_name, None)
    function = getattr(member, "func", None)

    if function is not None:
        return function(component, *args, **kwargs)

    bound_method = getattr(component, method_name)

    if not callable(bound_method):
        raise TypeError(
            f"Live listener '{method_name}' is not callable."
        )

    return bound_method(*args, **kwargs)


def _create_adapter(
    component_cls: type,
    bindings: dict[str, list[str]],
) -> type[EventListener]:
    """
    Create an EventListener class for a Live component class.

    EventBus registers this class, not a component instance.
    The component instance is resolved at dispatch time.
    """

    class LiveComponentEventListener(EventListener):

        should_queue = False
        priority = 100

        def handle(
            self,
            event: Event | str,
            *args: Any,
            **kwargs: Any,
        ) -> None:
            component = get_active_component()

            # The event may have been dispatched outside a Live
            # component request. There is no component to update.
            if component is None:
                return

            if not isinstance(component, component_cls):
                return

            name = _event_name(event)

            for pattern, method_names in bindings.items():
                if not fnmatchcase(name, pattern):
                    continue

                for method_name in method_names:
                    _invoke_listener(
                        component,
                        method_name,
                        event,
                        *args,
                        **kwargs,
                    )

    LiveComponentEventListener.__name__ = (
        f"{component_cls.__name__}EventListener"
    )

    LiveComponentEventListener.__qualname__ = (
        f"{component_cls.__qualname__}EventListener"
    )

    return LiveComponentEventListener


def register_live_listeners(component_cls: type) -> None:
    """
    Register a Live component's @listen methods with EventBus.

    Registration is idempotent for each component class.
    """
    bindings = _get_listener_bindings(component_cls)

    if not bindings:
        return

    with _lock:
        if component_cls in _adapters:
            return

        adapter_cls = _create_adapter(component_cls, bindings)

        for event_name in bindings:
            EventBus.listen(event_name, adapter_cls)

        _adapters[component_cls] = adapter_cls


def unregister_live_listeners(component_cls: type) -> None:
    """Unregister all event bindings for a Live component class."""
    with _lock:
        adapter_cls = _adapters.pop(component_cls, None)

        if adapter_cls is None:
            return

        for event_name in _get_listener_bindings(component_cls):
            EventBus.unlisten(event_name, adapter_cls)
