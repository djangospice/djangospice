
from __future__ import annotations

from typing import Any


LIVE_METADATA_ATTRIBUTE = "__live_metadata__"


def get_method_target(method: Any) -> Any:
    """
    Resolve an executable Method descriptor to its underlying callable.
    """
    target = getattr(method, "func", None)

    if callable(target):
        return target

    return method


def set_metadata(method: Any, key: str, value: Any) -> Any:
    """Attach Live metadata without replacing the method."""
    target = get_method_target(method)

    metadata = getattr(
        target,
        LIVE_METADATA_ATTRIBUTE,
        None,
    )

    if metadata is None:
        metadata = {}
        setattr(target, LIVE_METADATA_ATTRIBUTE, metadata)

    metadata[key] = value

    return method


def get_metadata(method: Any) -> dict[str, Any]:
    """Return metadata attached to a Live method."""
    target = get_method_target(method)

    return dict(
        getattr(target, LIVE_METADATA_ATTRIBUTE, {})
    )
