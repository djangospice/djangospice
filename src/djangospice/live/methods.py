
from __future__ import annotations

from typing import Any

from .metadata import (
    LIVE_METADATA_ATTRIBUTE,
    get_method_target,
)


def get_live_methods(component_class: type) -> dict[str, dict[str, Any]]:
    """
    Discover Live-specific method metadata across the class hierarchy.

    Subclass overrides replace inherited method metadata.
    """
    methods: dict[str, dict[str, Any]] = {}

    for cls in reversed(component_class.__mro__):
        for name, member in vars(cls).items():
            target = get_method_target(member)

            metadata = getattr(
                target,
                LIVE_METADATA_ATTRIBUTE,
                None,
            )

            if metadata is not None:
                methods[name] = dict(metadata)
            else:
                methods.pop(name, None)

    return methods


def get_update_methods(component_class: type, field: str | None = None) -> dict[str, tuple[str, ...]]:
    """Discover methods registered to handle state updates."""
    result = {}

    for name, metadata in get_live_methods(component_class).items():
        fields = metadata.get("on_update")

        if fields is None:
            continue

        if field is None or field in fields:
            result[name] = fields

    return result


def get_event_listeners(component_class: type, event: str | None = None) -> dict[str, tuple[str, ...]]:
    """Discover methods registered as event listeners."""
    result = {}

    for name, metadata in get_live_methods(component_class).items():
        events = metadata.get("listeners")

        if events is None:
            continue

        if event is None or event in events:
            result[name] = events

    return result
