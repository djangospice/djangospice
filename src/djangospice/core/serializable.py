
from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import MISSING, fields, is_dataclass
from typing import Any, TypeVar

from .serializer import deserialize, serialize


T = TypeVar("T", bound="Serializable")


class Serializable:
    """
    Base class for serializable Python objects.

    Supports ordinary classes, dataclasses, inheritance and slots.

    Serialization is based on instance state rather than dataclass
    field definitions.
    """

    __djangospice_serializable__ = True

    # Attributes excluded from serialization.
    __serialize_exclude__: frozenset[str] = frozenset()

    # --------------------------------------------------------
    # State inspection
    # --------------------------------------------------------

    @classmethod
    def _excluded_fields(cls) -> set[str]:
        """Collect excluded attributes throughout the MRO."""

        excluded = set()

        for base in reversed(cls.__mro__):
            excluded.update(
                getattr(base, "__serialize_exclude__", ())
            )

        return excluded

    def _state(self) -> dict[str, Any]:
        """
        Collect serializable instance attributes.

        Supports both __dict__ and __slots__.
        """

        state: dict[str, Any] = {}

        # Ordinary instance attributes.
        if hasattr(self, "__dict__"):
            state.update(vars(self))

        # Slotted attributes, including inherited slots.
        for cls in reversed(type(self).__mro__):
            slots = cls.__dict__.get("__slots__", ())

            if isinstance(slots, str):
                slots = (slots,)

            for name in slots:
                if name in {"__dict__", "__weakref__"}:
                    continue

                if hasattr(self, name):
                    state[name] = getattr(self, name)

        # Exclude transient attributes.
        excluded = self._excluded_fields()

        return {
            key: value
            for key, value in state.items()
            if key not in excluded
        }

    @classmethod
    def _field_names(cls) -> set[str]:
        """Return declared and dataclass field names."""

        names = set()

        for base in reversed(cls.__mro__):
            names.update(
                getattr(base, "__annotations__", {}).keys()
            )

            slots = base.__dict__.get("__slots__", ())

            if isinstance(slots, str):
                slots = (slots,)

            names.update(
                name for name in slots
                if name not in {"__dict__", "__weakref__"}
            )

            if is_dataclass(base):
                names.update(field.name for field in fields(base))

        return names

    # --------------------------------------------------------
    # Attribute access
    # --------------------------------------------------------

    def get(self, key: str, default: Any = None) -> Any:
        if key not in self._field_names() and key not in self._state():
            return default

        return getattr(self, key, default)

    def set(self, key: str | None = None, value: Any = None, **kwargs: Any) -> T:

        updates = {}

        if key is not None:
            updates[key] = value

        updates.update(kwargs)

        valid_fields = self._field_names() | set(self._state())

        for attr, attr_value in updates.items():
            if attr not in valid_fields:
                raise AttributeError(
                    f"{type(self).__name__} has no "
                    f"serializable attribute '{attr}'."
                )

            setattr(self, attr, attr_value)

        return self

    # --------------------------------------------------------
    # Serialization
    # --------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """
        Serialize the object's instance state.

        Nested objects and supported values are delegated
        to the shared serializer.
        """

        return {
            key: serialize(value)
            for key, value in self._state().items()
        }

    def to_json(self, **kwargs: Any) -> str:
        """Serialize this instance into JSON."""

        return json.dumps(self.to_dict(), **kwargs)

    # --------------------------------------------------------
    # Reconstruction
    # --------------------------------------------------------

    @classmethod
    def _restore(cls: type[T], data: dict[str, Any]) -> T:
        """
        Restore an object without invoking its constructor.

        This is important for objects whose constructors require
        arguments or generate execution identifiers.
        """

        instance = cls.__new__(cls)

        excluded = cls._excluded_fields()

        for key, value in data.items():
            if key in excluded:
                continue

            setattr(instance, key, deserialize(value))

        return instance

    @classmethod
    def from_dict(cls: type[T], data: dict[str, Any]) -> T:
        """
        Reconstruct an object from a dictionary.

        Accepts:
        - Ordinary dictionaries.
        - Dictionaries containing tagged nested values.
        - Fully tagged object representations.
        - Legacy dataclass representations.
        """

        if not isinstance(data, dict):
            raise TypeError(
                f"Expected dictionary, got {type(data).__name__}."
            )

        # Support complete tagged representations.
        if data.get("__type__") in {"object", "dataclass"}:
            instance = deserialize(data)

            if not isinstance(instance, cls):
                raise TypeError(
                    f"Expected {cls.__name__}, "
                    f"got {type(instance).__name__}."
                )

            return instance

        return cls._restore(data)

    @classmethod
    def from_json(cls: type[T], data: str) -> T:
        """Reconstruct an object from JSON."""

        return cls.from_dict(json.loads(data))

    # --------------------------------------------------------
    # Object operations
    # --------------------------------------------------------

    def copy(self: T) -> T:
        """Create a deep serialized copy."""

        return type(self).from_dict(self.to_dict())

    def update(self: T, **kwargs: Any) -> T:
        """Update existing declared attributes."""

        return self.set(**kwargs)

    def merge(self: T, other: T) -> T:
        """
        Merge another compatible instance.

        None values are ignored. Dictionaries, lists and sets
        are merged; other values are replaced.
        """

        if not isinstance(other, type(self)):
            raise TypeError(
                f"Cannot merge {type(other).__name__} "
                f"into {type(self).__name__}."
            )

        for key, incoming in other._state().items():

            if incoming is None:
                continue

            current = getattr(self, key, None)

            if isinstance(current, dict) and isinstance(incoming, dict):
                current.update(deepcopy(incoming))

            elif isinstance(current, list) and isinstance(incoming, list):
                current.extend(deepcopy(incoming))

            elif isinstance(current, set) and isinstance(incoming, set):
                current.update(deepcopy(incoming))

            else:
                setattr(self, key, deepcopy(incoming))

        return self

    def clear(self: T) -> T:
        """Reset serializable attributes to their defaults."""

        defaults: dict[str, Any] = {}

        for base in reversed(type(self).__mro__):

            if is_dataclass(base):
                for field in fields(base):
                    if field.default is not MISSING:
                        defaults[field.name] = deepcopy(field.default)

                    elif field.default_factory is not MISSING:
                        defaults[field.name] = field.default_factory()

            for name in base.__dict__.get("__annotations__", {}):
                if name in base.__dict__:
                    defaults[name] = deepcopy(base.__dict__[name])

        for key in self._state():
            if key in defaults:
                setattr(self, key, deepcopy(defaults[key]))
            else:
                setattr(self, key, None)

        return self

    def __repr__(self) -> str:
        state = self._state()

        attributes = ", ".join(
            f"{key}={value!r}"
            for key, value in state.items()
        )

        return f"{type(self).__name__}({attributes})"
