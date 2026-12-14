from collections import defaultdict
from fnmatch import fnmatchcase
from typing import Type

from .event import Event
from .listener import EventListener


class EventRegistry:
    _registry: dict[str, list[Type[EventListener]]] = defaultdict(list)

    @classmethod
    def normalize(cls, event: str | type[Event] | Event) -> str:
        if isinstance(event, Event):
            name = event.name
        elif isinstance(event, str):
            name = event.strip()
        elif isinstance(event, type) and issubclass(event, Event):
            name = event.name
        else:
            raise TypeError("Event must be an Event instance, Event subclass, or string.")

        if not name:
            raise ValueError("Event name cannot be empty.")

        return name

    @classmethod
    def register(cls, event: str | type[Event], listener_cls: type[EventListener]) -> None:
        event_name = cls.normalize(event)

        if not isinstance(listener_cls, type) or not issubclass(listener_cls, EventListener):
            raise TypeError("Listener must inherit from EventListener.")

        listeners = cls._registry[event_name]

        if listener_cls not in listeners:
            listeners.append(listener_cls)

    @classmethod
    def unregister(cls, event: str | type[Event], listener_cls: type[EventListener]) -> None:
        event_name = cls.normalize(event)
        listeners = cls._registry.get(event_name, [])

        if listener_cls in listeners:
            listeners.remove(listener_cls)

        if not listeners:
            cls._registry.pop(event_name, None)

    @classmethod
    def get_listeners(cls, event: str | type[Event] | Event) -> list[type[EventListener]]:
        event_name = cls.normalize(event)
        matches = []

        for pattern, listeners in cls._registry.items():
            if fnmatchcase(event_name, pattern):
                matches.extend(listeners)

        # De-duplicate listeners registered through multiple matching patterns.
        unique = list(dict.fromkeys(matches))

        return sorted(
            unique,
            key=lambda listener: getattr(listener, "priority", 100),
        )

    @classmethod
    def clear(cls) -> None:
        cls._registry.clear()


