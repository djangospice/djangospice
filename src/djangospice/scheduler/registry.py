from threading import RLock
from typing import Iterable

from .definition import TaskDefinition
from .exceptions import DuplicateScheduleError


class ScheduleRegistry:
    """Process-local registry of immutable schedule definitions."""

    def __init__(self):
        self._items: dict[str, TaskDefinition] = {}
        self._lock = RLock()

    def register(self, definition: TaskDefinition) -> TaskDefinition:
        with self._lock:
            existing = self._items.get(definition.key)
            if existing is not None:
                if existing == definition:
                    return existing
                raise DuplicateScheduleError(
                    f"Schedule {definition.key!r} is already registered. "
                    "Give each schedule a distinct id with schedule.job(..., id='...')."
                )
            self._items[definition.key] = definition
        return definition

    def register_many(self, definitions: Iterable[TaskDefinition]):
        definitions = tuple(definitions)
        # Validate the entire batch before mutating the registry.
        pending: dict[str, TaskDefinition] = {}
        with self._lock:
            for definition in definitions:
                existing = self._items.get(definition.key) or pending.get(definition.key)
                if existing is not None and existing != definition:
                    raise DuplicateScheduleError(f"Duplicate schedule identity: {definition.key!r}")
                pending[definition.key] = definition
            self._items.update(pending)
        return tuple(pending.values())

    def get(self, key: str) -> TaskDefinition | None:
        with self._lock:
            return self._items.get(key)

    def all(self, namespace: str | None = None) -> tuple[TaskDefinition, ...]:
        with self._lock:
            values = tuple(self._items.values())
        if namespace is not None:
            values = tuple(item for item in values if item.namespace == namespace)
        return values

    def unregister(self, key: str) -> bool:
        with self._lock:
            return self._items.pop(key, None) is not None

    def clear(self, namespace: str | None = None) -> None:
        with self._lock:
            if namespace is None:
                self._items.clear()
            else:
                self._items = {key: value for key, value in self._items.items() if value.namespace != namespace}

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)


registry = ScheduleRegistry()
