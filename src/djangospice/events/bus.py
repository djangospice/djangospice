from __future__ import annotations

import logging
from typing import Any

from djangospice.core.resolvers import get_instance_path, get_class_path

from .event import Event
from .jobs import ExecuteListener
from .listener import EventListener
from .registry import EventRegistry


logger = logging.getLogger(__name__)


class EventBus:

    @classmethod
    def listen(cls, event: str | type[Event], listener_cls: type[EventListener]) -> None:
        EventRegistry.register(event, listener_cls)

    @classmethod
    def unlisten(cls, event: str | type[Event], listener_cls: type[EventListener]) -> None:
        EventRegistry.unregister(event, listener_cls)

    @classmethod
    def listeners(cls, event: str | Event) -> list[type[EventListener]]:
        return EventRegistry.get_listeners(event)

    @classmethod
    def dispatch(cls, event: Event | str, *args: Any, **kwargs: Any) -> list[Any]:

        if isinstance(event, Event):
            if args or kwargs:
                raise TypeError(
                    "Structured events contain their own payload. "
                    "Additional arguments are only supported for named events."
                )

            event_name = EventRegistry.normalize(event)
            structured_event = True

        elif isinstance(event, str):
            event_name = EventRegistry.normalize(event)
            structured_event = False

        else:
            raise TypeError(
                "Event must be an Event instance or a string."
            )

        listeners = cls.listeners(event_name)

        if not listeners:
            logger.debug(
                "Event '%s' dispatched without listeners.",
                event_name,
            )
            return []

        results = []

        for listener_cls in listeners:

            # Queued listener
            if getattr(listener_cls, "should_queue", False):

                listener_path = get_class_path(listener_cls)

                if structured_event:
                    event_path = get_instance_path(event)

                    job = ExecuteListener(
                        listener_path=listener_path,
                        event_name=event_name,
                        event_path=event_path,
                        event_data=event.to_dict(),
                    )
                else:
                    job = ExecuteListener(
                        listener_path=listener_path,
                        event_name=event_name,
                        event_args=list(args),
                        event_kwargs=kwargs,
                    )

                handler = job.dispatch()
                results.append(handler)
                continue

            # Synchronous listener
            listener = listener_cls()

            if structured_event:
                results.append(listener.handle(event))
            else:
                results.append(
                    listener.handle(event_name, *args, **kwargs)
                )

        return results


