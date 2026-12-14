from typing import Type, Union

from .bus import EventBus
from .event import Event
from .listener import EventListener
from .subscriber import EventSubscriber


def listen(event: Union[str, Type[Event]]):
    """Register a standalone event listener."""

    def decorator(listener_cls: Type[EventListener]):

        EventBus.listen(event, listener_cls)

        return listener_cls

    return decorator


def subscribe(subscriber_cls: Type[EventSubscriber]):
    """Register a subscriber containing multiple event bindings."""

    instance = subscriber_cls()
    instance.subscribe()

    return subscriber_cls

