from typing import Any, Callable

from .metadata import get_metadata, set_metadata
from .registry import Registry

from .computed import Computed


def component(exec_klass):
    Registry.register(exec_klass)
    return exec_klass


def on_update(*fields: str):
    """
    Register a method to run when component state changes.

    Example:

        @on_update("search")
        def search_updated(self, value):
            self.page = 1

    Multiple fields can be observed:

        @on_update("search", "category")
        def filters_updated(self, value):
            self.page = 1
    """
    if not fields:
        raise ValueError(
            "@on_update requires at least one state field."
        )

    if any(not isinstance(field, str) or not field for field in fields):
        raise ValueError(
            "State field names must be non-empty strings."
        )

    def decorator(method: Any) -> Any:
        return set_metadata(
            method,
            "on_update",
            tuple(fields),
        )

    return decorator


def on_event(event: str):
    """
    Register a method as a listener for a Live component event.
    """
    if not isinstance(event, str) or not event.strip():
        raise ValueError("Event name cannot be empty.")

    def decorator(method: Any) -> Any:
        metadata = get_metadata(method)

        events = list(metadata.get("listeners", ()))

        if event not in events:
            events.append(event)

        return set_metadata(
            method,
            "listeners",
            tuple(events),
        )

    return decorator


def computed(func: Callable[[Any], Any] | None = None, *, cache: bool = True):
    """
    Mark a method as a computed Live property.

    Supports both forms:

        @computed
        def total(self):
            ...

        @computed(cache=False)
        def current_value(self):
            ...
    """

    def decorator(method: Callable[[Any], Any]) -> Computed[Any]:
        return Computed(method, cache=cache)

    if func is not None:
        return decorator(func)

    return decorator
