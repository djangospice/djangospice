
from __future__ import annotations

import json

from collections.abc import Iterable, Mapping
from typing import Any

from .props import LiveState


def is_state(value: Any) -> bool:
    """Check whether a class attribute is a Live state declaration."""
    return isinstance(value, LiveState)


def get_states(component_class: type) -> dict[str, LiveState]:
    """
    Collect state declarations across the component inheritance tree.

    Subclasses can override inherited state declarations.
    """
    states: dict[str, LiveState] = {}

    for cls in reversed(component_class.__mro__):
        for name, value in vars(cls).items():
            if is_state(value):
                states[name] = value
            elif name in states:
                states.pop(name)

    return states


def serialize_state(component: Any, *, exclude: Iterable[str] = ()) -> dict[str, Any]:
    """Serialize all declared component state."""
    excluded = set(exclude)
    result = {}

    for name, state in get_states(type(component)).items():
        if name in excluded:
            continue

        result[name] = state.serialize(getattr(component, name))

    # Validate JSON compatibility.
    json.dumps(result)

    return result


def hydrate_state(component: Any, data: Mapping[str, Any], *, exclude: Iterable[str] = ()) -> None:
    """
    Restore declared component state.

    Unknown and excluded fields are ignored.
    """
    if not isinstance(data, Mapping):
        raise TypeError("Component state must be a mapping.")

    excluded = set(exclude)
    states = get_states(type(component))

    for name, value in data.items():
        if name in excluded:
            continue

        state = states.get(name)

        if state is None:
            continue

        setattr(
            component,
            name,
            state.deserialize(value),
        )
