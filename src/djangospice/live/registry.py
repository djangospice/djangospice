import threading

from django.core.exceptions import ImproperlyConfigured

from djangospice.exec.identity import ClassIdentity

from .component import LiveComponent
from .listeners import (
    register_live_listeners,
    unregister_live_listeners,
)


class Registry:
    """
    Thread-safe registry for Live component classes.

    Registry extends the executable registration approach
    with automatic registration of component event listeners.
    """

    instances: dict[str, type[LiveComponent]] = {}

    _lock = threading.RLock()

    @classmethod
    def get_key(cls, live_klass: type[LiveComponent]) -> str:
        """Return the unique identity of a Live component class."""
        return ClassIdentity.from_class(live_klass).to_string()

    @classmethod
    def can_register(cls, live_klass: type) -> bool:
        """Determine whether a class can be registered as a Live component."""
        return (
            isinstance(live_klass, type)
            and issubclass(live_klass, LiveComponent)
            and getattr(live_klass, "__live_component__", False)
        )

    @classmethod
    def register(
        cls,
        live_klass: type[LiveComponent],
    ) -> type[LiveComponent] | None:
        """
        Register a Live component class.

        Also registers its declared @listen methods with the
        existing EventBus through the Live event-listener adapter.
        """
        if not cls.can_register(live_klass):
            return None

        key = cls.get_key(live_klass)

        with cls._lock:
            existing = cls.instances.get(key)

            if existing is live_klass:
                return live_klass

            if existing is not None:
                raise ImproperlyConfigured(
                    f"Live component '{key}' is already registered by "
                    f"{existing.__module__}.{existing.__qualname__}."
                )

            # Register event listeners before publishing the component.
            register_live_listeners(live_klass)

            cls.instances[key] = live_klass

        return live_klass

    @classmethod
    def unregister(cls, identifier: str) -> None:
        """Unregister a Live component by its identity."""
        with cls._lock:
            live_klass = cls.instances.pop(identifier, None)

            if live_klass is not None:
                unregister_live_listeners(live_klass)

    @classmethod
    def unregister_app(cls, app_name: str) -> None:
        """Unregister all Live components belonging to an application."""
        with cls._lock:
            keys = [
                key
                for key, live_klass in cls.instances.items()
                if getattr(live_klass, "app_name", None) == app_name
            ]

            for key in keys:
                live_klass = cls.instances.pop(key)
                unregister_live_listeners(live_klass)

    @classmethod
    def get(cls, identifier: str) -> type[LiveComponent]:
        """Retrieve a registered Live component by its identity."""
        with cls._lock:
            try:
                return cls.instances[identifier]
            except KeyError:
                raise LookupError(
                    f"Live component '{identifier}' is not registered."
                ) from None

    @classmethod
    def get_for_class(
        cls,
        live_klass: type[LiveComponent],
    ) -> type[LiveComponent]:
        """Retrieve a registered Live component by its class."""
        return cls.get(cls.get_key(live_klass))

    @classmethod
    def is_registered(cls, live_klass: type[LiveComponent]) -> bool:
        """Check whether a Live component class is registered."""
        key = cls.get_key(live_klass)

        with cls._lock:
            return cls.instances.get(key) is live_klass

    @classmethod
    def clear(cls) -> None:
        """Unregister all Live components and their event listeners."""
        with cls._lock:
            live_classes = list(cls.instances.values())

            cls.instances.clear()

            for live_klass in live_classes:
                unregister_live_listeners(live_klass)
