
from __future__ import annotations

import copy

from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from numbers import Real
from typing import Any
from uuid import UUID


MISSING = object()


# ---------------------------------------------------------------------
# Base Live State
# ---------------------------------------------------------------------

class LiveState:
    """
    Base descriptor for reactive Live component state.

    State declarations live at class level, while values are stored
    independently on each component instance.
    """

    def __init__(
        self,
        default: Any = MISSING,
        *,
        default_factory: Callable[[], Any] | None = None,
        nullable: bool = False,
        choices: Iterable[Any] | None = None,
        validators: Iterable[Callable[[Any], Any]] | None = None,
    ):
        if default is not MISSING and default_factory is not None:
            raise TypeError(
                "Specify either default or default_factory, not both."
            )

        self.default = default
        self.default_factory = default_factory
        self.nullable = nullable
        self.choices = tuple(choices) if choices is not None else None
        self.validators = tuple(validators or ())

        self.name: str | None = None
        self.storage_name: str | None = None

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name
        self.storage_name = f"_live_state_{name}"

    def __get__(self, instance: Any, owner: type | None = None) -> Any:
        if instance is None:
            return self

        assert self.storage_name is not None

        if self.storage_name not in instance.__dict__:
            value = self.get_default()

            instance.__dict__[self.storage_name] = self.prepare_value(
                instance,
                value,
            )

        return instance.__dict__[self.storage_name]

    def __set__(self, instance: Any, value: Any) -> None:
        assert self.storage_name is not None

        old_value = instance.__dict__.get(
            self.storage_name,
            MISSING,
        )

        value = self.normalize(value)
        self.validate(value)

        prepared = self.prepare_value(instance, value)
        instance.__dict__[self.storage_name] = prepared

        if old_value is MISSING or not self.values_equal(
            old_value,
            prepared,
        ):
            self.notify_change(instance, old_value, prepared)

    def __delete__(self, instance: Any) -> None:
        self.__set__(instance, self.get_default())

    def get_default(self) -> Any:
        if self.default_factory is not None:
            value = self.default_factory()

        elif self.default is not MISSING:
            value = copy.deepcopy(self.default)

        elif self.nullable:
            value = None

        else:
            raise ValueError(
                f"LiveState '{self.name}' has no default value."
            )

        return self.normalize(value)

    def normalize(self, value: Any) -> Any:
        if value is None:
            if self.nullable:
                return None

            raise TypeError(
                f"LiveState '{self.name}' cannot be None."
            )

        return value

    def validate(self, value: Any) -> None:
        if value is None:
            return

        if self.choices is not None and value not in self.choices:
            raise ValueError(
                f"Invalid value for state '{self.name}': {value!r}. "
                f"Expected one of {self.choices!r}."
            )

        for validator in self.validators:
            validator(value)

    def prepare_value(self, instance: Any, value: Any) -> Any:
        """Prepare the value for instance storage."""
        return value

    def notify_change(
        self,
        instance: Any,
        old_value: Any,
        new_value: Any,
    ) -> None:
        callback = getattr(instance, "_live_state_changed", None)

        if callable(callback):
            callback(self.name, old_value, new_value)
        else:
            dirty = instance.__dict__.setdefault(
                "_live_state_dirty",
                set(),
            )
            dirty.add(self.name)

    def values_equal(self, first: Any, second: Any) -> bool:
        return first == second

    def serialize(self, value: Any) -> Any:
        """Convert state values into JSON-compatible values."""

        if value is None or isinstance(value, (str, int, float, bool)):
            return value

        if isinstance(value, Decimal):
            return str(value)

        if isinstance(value, UUID):
            return str(value)

        if isinstance(value, datetime):
            return value.isoformat()

        if isinstance(value, date):
            return value.isoformat()

        if isinstance(value, time):
            return value.isoformat()

        if isinstance(value, Mapping):
            return {
                str(key): self.serialize(item)
                for key, item in value.items()
            }

        if isinstance(value, (list, tuple, set, frozenset)):
            return [
                self.serialize(item)
                for item in value
            ]

        if hasattr(value, "isoformat"):
            return value.isoformat()

        raise TypeError(
            f"LiveState '{self.name}' contains a non-serializable "
            f"value of type {type(value).__name__}."
        )

    def deserialize(self, value: Any) -> Any:
        """Normalize a value received from a serialized snapshot."""
        return self.normalize(value)

    def clone(self) -> LiveState:
        """Create an independent descriptor declaration."""
        return copy.copy(self)


# ---------------------------------------------------------------------
# String Properties
# ---------------------------------------------------------------------

class LiveChar(LiveState):
    """Reactive string state."""

    def __init__(
        self,
        default: str = "",
        *,
        max_length: int | None = None,
        strip: bool = False,
        **kwargs: Any,
    ):
        self.max_length = max_length
        self.strip = strip

        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> str | None:
        value = super().normalize(value)

        if value is None:
            return None

        if not isinstance(value, str):
            raise TypeError(
                f"LiveState '{self.name}' must be a string."
            )

        if self.strip:
            value = value.strip()

        if self.max_length is not None and len(value) > self.max_length:
            raise ValueError(
                f"LiveState '{self.name}' cannot exceed "
                f"{self.max_length} characters."
            )

        return value


class LiveText(LiveChar):
    """Reactive long-form text state."""


# ---------------------------------------------------------------------
# Numeric Properties
# ---------------------------------------------------------------------

class LiveNumber(LiveState):
    """Reactive numeric state accepting integers and floats."""

    def __init__(self, default: int | float = 0, **kwargs: Any):
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> int | float | None:
        value = super().normalize(value)

        if value is None:
            return None

        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(
                f"LiveState '{self.name}' must be a number."
            )

        return value


class LiveInteger(LiveState):
    """Reactive integer state."""

    def __init__(self, default: int = 0, **kwargs: Any):
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> int | None:
        value = super().normalize(value)

        if value is None:
            return None

        if isinstance(value, bool):
            raise TypeError(
                f"LiveState '{self.name}' must be an integer."
            )

        if isinstance(value, float) and not value.is_integer():
            raise ValueError(
                f"LiveState '{self.name}' cannot contain a fractional value."
            )

        if isinstance(value, Decimal) and value != value.to_integral_value():
            raise ValueError(
                f"LiveState '{self.name}' cannot contain a fractional value."
            )

        try:
            return int(value)

        except (TypeError, ValueError, OverflowError) as exc:
            raise TypeError(
                f"LiveState '{self.name}' must be an integer."
            ) from exc


class LiveFloat(LiveState):
    """Reactive floating-point state."""

    def __init__(self, default: float = 0.0, **kwargs: Any):
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> float | None:
        value = super().normalize(value)

        if value is None:
            return None

        if isinstance(value, bool):
            raise TypeError(
                f"LiveState '{self.name}' must be a float."
            )

        try:
            return float(value)

        except (TypeError, ValueError, OverflowError) as exc:
            raise TypeError(
                f"LiveState '{self.name}' must be a float."
            ) from exc


class LiveDouble(LiveFloat):
    """
    Reactive double-precision floating-point state.

    Accepts numeric inputs and converts them into Python float,
    which uses double-precision floating-point representation.
    """

    def __init__(
        self,
        default: int | float | Decimal = 0.0,
        **kwargs: Any,
    ):
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> float | None:
        value = LiveState.normalize(self, value)

        if value is None:
            return None

        if isinstance(value, bool) or not isinstance(
            value,
            (Real, Decimal),
        ):
            raise TypeError(
                f"LiveState '{self.name}' must be a number."
            )

        try:
            return float(value)

        except (TypeError, ValueError, OverflowError) as exc:
            raise TypeError(
                f"LiveState '{self.name}' must be a valid number."
            ) from exc


class LiveBoolean(LiveState):
    """Reactive boolean state."""

    def __init__(self, default: bool = False, **kwargs: Any):
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> bool | None:
        value = super().normalize(value)

        if value is None:
            return None

        if not isinstance(value, bool):
            raise TypeError(
                f"LiveState '{self.name}' must be a boolean."
            )

        return value


class LiveDecimal(LiveState):
    """Reactive decimal state for precision-sensitive values."""

    def __init__(
        self,
        default: Decimal | int | float | str = Decimal("0"),
        **kwargs: Any,
    ):
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> Decimal | None:
        value = super().normalize(value)

        if value is None:
            return None

        if isinstance(value, bool):
            raise TypeError(
                f"LiveState '{self.name}' must be a valid decimal."
            )

        if isinstance(value, float):
            value = str(value)

        try:
            return Decimal(value)

        except (InvalidOperation, TypeError, ValueError) as exc:
            raise TypeError(
                f"LiveState '{self.name}' must be a valid decimal."
            ) from exc

    def serialize(self, value: Any) -> Any:
        return str(value) if value is not None else None

    def deserialize(self, value: Any) -> Decimal | None:
        return self.normalize(value)


# ---------------------------------------------------------------------
# Tracked Collection Implementations
# ---------------------------------------------------------------------

class _TrackedList(list):
    """List that notifies its owning state when mutated."""

    def __init__(
        self,
        values: Iterable[Any],
        callback: Callable,
    ):
        super().__init__(values)
        self._callback = callback

    def _changed(self) -> None:
        self._callback()

    def append(self, value: Any) -> None:
        super().append(value)
        self._changed()

    def extend(self, values: Iterable[Any]) -> None:
        values = list(values)

        if values:
            super().extend(values)
            self._changed()

    def insert(self, index: int, value: Any) -> None:
        super().insert(index, value)
        self._changed()

    def remove(self, value: Any) -> None:
        super().remove(value)
        self._changed()

    def pop(self, index: int = -1) -> Any:
        value = super().pop(index)
        self._changed()
        return value

    def clear(self) -> None:
        if self:
            super().clear()
            self._changed()

    def reverse(self) -> None:
        if len(self) > 1:
            super().reverse()
            self._changed()

    def sort(self, *args: Any, **kwargs: Any) -> None:
        super().sort(*args, **kwargs)
        self._changed()

    def __setitem__(self, key: Any, value: Any) -> None:
        super().__setitem__(key, value)
        self._changed()

    def __delitem__(self, key: Any) -> None:
        super().__delitem__(key)
        self._changed()

    def __iadd__(self, values: Iterable[Any]):
        super().__iadd__(values)
        self._changed()
        return self

    def __imul__(self, count: int):
        super().__imul__(count)
        self._changed()
        return self


class _TrackedDict(dict):
    """Dictionary that notifies its owning state when mutated."""

    def __init__(
        self,
        values: Mapping,
        callback: Callable,
    ):
        super().__init__(values)
        self._callback = callback

    def _changed(self) -> None:
        self._callback()

    def __setitem__(self, key: Any, value: Any) -> None:
        super().__setitem__(key, value)
        self._changed()

    def __delitem__(self, key: Any) -> None:
        super().__delitem__(key)
        self._changed()

    def clear(self) -> None:
        if self:
            super().clear()
            self._changed()

    def pop(self, key: Any, *args: Any) -> Any:
        existed = key in self
        value = super().pop(key, *args)

        if existed:
            self._changed()

        return value

    def popitem(self) -> tuple[Any, Any]:
        value = super().popitem()
        self._changed()
        return value

    def setdefault(self, key: Any, default: Any = None) -> Any:
        if key in self:
            return self[key]

        value = super().setdefault(key, default)
        self._changed()
        return value

    def update(self, *args: Any, **kwargs: Any) -> None:
        values = dict(*args, **kwargs)

        if values:
            super().update(values)
            self._changed()

    def __ior__(self, other: Mapping):
        self.update(other)
        return self


class _TrackedSet(set):
    """Set that notifies its owning state when mutated."""

    def __init__(self, values: Iterable[Any], callback: Callable):
        super().__init__(values)
        self._callback = callback

    def _changed(self):
        self._callback()

    def add(self, value: Any) -> None:
        size = len(self)
        super().add(value)

        if len(self) != size:
            self._changed()

    def discard(self, value: Any) -> None:
        size = len(self)
        super().discard(value)

        if len(self) != size:
            self._changed()

    def remove(self, value: Any) -> None:
        super().remove(value)
        self._changed()

    def pop(self) -> Any:
        value = super().pop()
        self._changed()
        return value

    def clear(self) -> None:
        if self:
            super().clear()
            self._changed()

    def update(self, *others: Iterable[Any]) -> None:
        size = len(self)
        super().update(*others)

        if len(self) != size:
            self._changed()

    def difference_update(self, *others: Iterable[Any]) -> None:
        size = len(self)
        super().difference_update(*others)

        if len(self) != size:
            self._changed()

    def intersection_update(self, *others: Iterable[Any]) -> None:
        size = len(self)
        super().intersection_update(*others)

        if len(self) != size:
            self._changed()

    def symmetric_difference_update(self, other: Iterable[Any]) -> None:
        before = self.copy()
        super().symmetric_difference_update(other)

        if self != before:
            self._changed()


# ---------------------------------------------------------------------
# Collection Properties
# ---------------------------------------------------------------------

class LiveList(LiveState):
    """Reactive list state with in-place mutation tracking."""

    def __init__(
        self,
        default: Any = MISSING,
        *,
        item_type: type | tuple[type, ...] | None = None,
        **kwargs: Any,
    ):
        self.item_type = item_type

        if default is MISSING:
            kwargs.setdefault("default_factory", list)
            super().__init__(**kwargs)
        else:
            super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> list | None:
        value = super().normalize(value)

        if value is None:
            return None

        if not isinstance(value, (list, tuple)):
            raise TypeError(
                f"LiveState '{self.name}' must be a list or tuple."
            )

        result = list(value)

        if self.item_type is not None:
            for item in result:
                if not isinstance(item, self.item_type):
                    raise TypeError(
                        f"Invalid item type in state '{self.name}'. "
                        f"Expected {self.item_type}."
                    )

        return result

    def prepare_value(self, instance: Any, value: Any) -> Any:
        if value is None:
            return None

        return _TrackedList(
            value,
            lambda: self.notify_change(
                instance,
                MISSING,
                instance.__dict__[self.storage_name],
            ),
        )

    def serialize(self, value: Any) -> Any:
        return super().serialize(value)

    def deserialize(self, value: Any) -> Any:
        return self.normalize(value)


class LiveDict(LiveState):
    """Reactive dictionary state with in-place mutation tracking."""

    def __init__(
        self,
        default: Any = MISSING,
        *,
        key_type: type | tuple[type, ...] | None = None,
        value_type: type | tuple[type, ...] | None = None,
        **kwargs: Any,
    ):
        self.key_type = key_type
        self.value_type = value_type

        if default is MISSING:
            kwargs.setdefault("default_factory", dict)
            super().__init__(**kwargs)
        else:
            super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> dict | None:
        value = super().normalize(value)

        if value is None:
            return None

        if not isinstance(value, Mapping):
            raise TypeError(
                f"LiveState '{self.name}' must be a dictionary."
            )

        result = dict(value)

        for key, item in result.items():
            if self.key_type is not None and not isinstance(
                key,
                self.key_type,
            ):
                raise TypeError(
                    f"Invalid key type in state '{self.name}'."
                )

            if self.value_type is not None and not isinstance(
                item,
                self.value_type,
            ):
                raise TypeError(
                    f"Invalid value type in state '{self.name}'."
                )

        return result

    def prepare_value(self, instance: Any, value: Any) -> Any:
        if value is None:
            return None

        return _TrackedDict(
            value,
            lambda: self.notify_change(
                instance,
                MISSING,
                instance.__dict__[self.storage_name],
            ),
        )

    def serialize(self, value: Any) -> Any:
        return super().serialize(value)

    def deserialize(self, value: Any) -> Any:
        return self.normalize(value)


class LiveSet(LiveState):
    """Reactive set state with in-place mutation tracking."""

    def __init__(
        self,
        default: Any = MISSING,
        **kwargs: Any,
    ):
        if default is MISSING:
            kwargs.setdefault("default_factory", set)
            super().__init__(**kwargs)
        else:
            super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> set | None:
        value = super().normalize(value)

        if value is None:
            return None

        if not isinstance(value, (set, frozenset, list, tuple)):
            raise TypeError(
                f"LiveState '{self.name}' must be a set or iterable."
            )

        return set(value)

    def prepare_value(self, instance: Any, value: Any) -> Any:
        if value is None:
            return None

        return _TrackedSet(
            value,
            lambda: self.notify_change(
                instance,
                MISSING,
                instance.__dict__[self.storage_name],
            ),
        )

    def serialize(self, value: Any) -> Any:
        return super().serialize(value)

    def deserialize(self, value: Any) -> Any:
        return self.normalize(value)


# ---------------------------------------------------------------------
# Date and Time Properties
# ---------------------------------------------------------------------

class LiveDate(LiveState):
    """Reactive date state."""

    def __init__(self, default: date | None = None, **kwargs: Any):
        kwargs.setdefault("nullable", True)
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> date | None:
        value = super().normalize(value)

        if value is None:
            return None

        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        if isinstance(value, str):
            try:
                return date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError(
                    f"LiveState '{self.name}' must be a valid ISO date."
                ) from exc

        raise TypeError(
            f"LiveState '{self.name}' must be a date."
        )

    def serialize(self, value: Any) -> Any:
        return value.isoformat() if value is not None else None


class LiveDateTime(LiveState):
    """Reactive datetime state."""

    def __init__(
        self,
        default: datetime | None = None,
        **kwargs: Any,
    ):
        kwargs.setdefault("nullable", True)
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> datetime | None:
        value = super().normalize(value)

        if value is None:
            return None

        if isinstance(value, datetime):
            return value

        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value)
            except ValueError as exc:
                raise ValueError(
                    f"LiveState '{self.name}' must be a valid datetime."
                ) from exc

        raise TypeError(
            f"LiveState '{self.name}' must be a datetime."
        )

    def serialize(self, value: Any) -> Any:
        return value.isoformat() if value is not None else None


class LiveTime(LiveState):
    """Reactive time state."""

    def __init__(self, default: time | None = None, **kwargs: Any):
        kwargs.setdefault("nullable", True)
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> time | None:
        value = super().normalize(value)

        if value is None:
            return None

        if isinstance(value, time):
            return value

        if isinstance(value, str):
            try:
                return time.fromisoformat(value)
            except ValueError as exc:
                raise ValueError(
                    f"LiveState '{self.name}' must be a valid time."
                ) from exc

        raise TypeError(
            f"LiveState '{self.name}' must be a time."
        )

    def serialize(self, value: Any) -> Any:
        return value.isoformat() if value is not None else None


# ---------------------------------------------------------------------
# UUID Property
# ---------------------------------------------------------------------

class LiveUUID(LiveState):
    """Reactive UUID state."""

    def __init__(self, default: UUID | str | None = None, **kwargs: Any):
        kwargs.setdefault("nullable", True)
        super().__init__(default, **kwargs)

    def normalize(self, value: Any) -> UUID | None:
        value = super().normalize(value)

        if value is None:
            return None

        if isinstance(value, UUID):
            return value

        try:
            return UUID(str(value))

        except (ValueError, TypeError, AttributeError) as exc:
            raise TypeError(
                f"LiveState '{self.name}' must be a valid UUID."
            ) from exc

    def serialize(self, value: Any) -> Any:
        return str(value) if value is not None else None


class LiveModels(LiveState):
    """
    Reactive collection of Django model instances.

    Accepts:
        - Django QuerySets
        - Lists of model instances
        - Tuples of model instances

    Model instances are serialized as references containing their
    app label, model name and primary key. During deserialization,
    those references are resolved back into model instances.

    Example:
        class Apps(LiveComponent):
            apps = LiveModelList()

        class Users(LiveComponent):
            users = LiveModelList(model=User)
    """

    SNAPSHOT_TYPE = "model_list"

    def __init__(
        self,
        default=None,
        *,
        model=None,
        **kwargs,
    ):
        self.model = model

        if default is None:
            kwargs.setdefault("default_factory", list)
            super().__init__(**kwargs)
        else:
            super().__init__(default, **kwargs)

    def _get_model_class(self, model=None):
        """Resolve a model class or Django model label."""

        from django.apps import apps
        from django.db.models import Model

        model = model or self.model

        if model is None:
            return None

        if isinstance(model, str):
            resolved = apps.get_model(model)

            if resolved is None:
                raise LookupError(
                    f"Could not resolve Django model '{model}'."
                )

            return resolved

        if isinstance(model, type) and issubclass(model, Model):
            return model

        raise TypeError(
            "LiveModelList model must be a Django model class "
            "or an app_label.ModelName string."
        )

    def _validate_model(self, instance):
        """Validate an individual model instance."""

        from django.db.models import Model

        if not isinstance(instance, Model):
            raise TypeError(
                f"LiveState '{self.name}' only accepts Django model "
                f"instances. Received {type(instance).__name__}."
            )

        expected = self._get_model_class()

        if expected is not None and not isinstance(instance, expected):
            raise TypeError(
                f"LiveState '{self.name}' expects instances of "
                f"{expected.__name__}, received "
                f"{type(instance).__name__}."
            )

        if instance.pk is None:
            raise ValueError(
                f"Unsaved model instances cannot be stored in "
                f"LiveState '{self.name}'."
            )

        return instance

    def normalize(self, value):
        value = super().normalize(value)

        if value is None:
            return None

        from django.db.models import QuerySet

        if isinstance(value, QuerySet):
            value = list(value)

        if not isinstance(value, (list, tuple)):
            raise TypeError(
                f"LiveState '{self.name}' must be a QuerySet, "
                f"list or tuple of Django model instances."
            )

        return [
            self._validate_model(item)
            for item in value
        ]

    def prepare_value(self, instance, value):
        if value is None:
            return None

        return _TrackedList(
            value,
            lambda: self.notify_change(
                instance,
                MISSING,
                instance.__dict__[self.storage_name],
            ),
        )

    def serialize(self, value):
        """Serialize model instances into lightweight references."""

        if value is None:
            return None

        items = []

        for instance in value:
            instance = self._validate_model(instance)

            model = instance._meta

            items.append({
                "__type__": "model",
                "app_label": model.app_label,
                "model": model.model_name,
                "pk": super().serialize(instance.pk),
            })

        return {
            "__type__": self.SNAPSHOT_TYPE,
            "items": items,
        }

    def get_queryset(self, model, instance=None):
        """
        Return the queryset used to restore model references.

        Override this method when model restoration needs additional
        restrictions, such as tenant or user-based filtering.
        """

        return model._default_manager.all()

    def deserialize(self, value, instance=None):
        """Restore model references into Django model instances."""

        if value is None:
            return None

        if not isinstance(value, dict):
            raise TypeError(
                f"Invalid snapshot for LiveModelList '{self.name}'."
            )

        if value.get("__type__") != self.SNAPSHOT_TYPE:
            raise TypeError(
                f"Invalid snapshot type for LiveModelList '{self.name}'."
            )

        items = value.get("items")

        if not isinstance(items, list):
            raise TypeError(
                f"Invalid model collection in state '{self.name}'."
            )

        from django.apps import apps

        expected_model = self._get_model_class()
        restored = []

        for reference in items:
            if not isinstance(reference, dict):
                raise TypeError(
                    f"Invalid model reference in state '{self.name}'."
                )

            if reference.get("__type__") != "model":
                raise TypeError(
                    f"Invalid model reference in state '{self.name}'."
                )

            app_label = reference.get("app_label")
            model_name = reference.get("model")
            pk = reference.get("pk")

            if not app_label or not model_name or pk is None:
                raise ValueError(
                    f"Incomplete model reference in state '{self.name}'."
                )

            model = apps.get_model(app_label, model_name)

            if model is None:
                raise LookupError(
                    f"Could not resolve model "
                    f"'{app_label}.{model_name}'."
                )

            if expected_model is not None and not issubclass(
                model, expected_model
            ):
                raise TypeError(
                    f"Snapshot model '{model._meta.label}' is not "
                    f"compatible with '{expected_model._meta.label}'."
                )

            pk = model._meta.pk.to_python(pk)

            queryset = self.get_queryset(model, instance)

            try:
                obj = queryset.get(pk=pk)
            except model.DoesNotExist as exc:
                raise LookupError(
                    f"Could not restore {model._meta.label} "
                    f"with primary key {pk!r}."
                ) from exc

            restored.append(obj)

        return self.normalize(restored)
