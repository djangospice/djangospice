
from __future__ import annotations

from typing import Any

from djangospice.core.resolvers import resolve_class
from djangospice.queue import Job

from .event import Event
from .listener import EventListener


class ExecuteListener(Job):
    """
    Executes an event listener through the Jobs subsystem.

    Supports:
    - Structured Event instances.
    - Named events with positional and keyword arguments.
    """

    def __init__(
        self,
        *,
        listener_path: str,
        event_name: str,
        event_path: str | None = None,
        event_data: dict[str, Any] | None = None,
        event_args: list[Any] | None = None,
        event_kwargs: dict[str, Any] | None = None,
    ) -> None:

        super().__init__()

        self.listener_path = listener_path
        self.event_name = event_name

        # Structured event payload
        self.event_path = event_path
        self.event_data = event_data if event_data is not None else {}

        # Named event arguments
        self.args = event_args if event_args is not None else []
        self.kwargs = event_kwargs if event_kwargs is not None else {}

    def handle(self) -> Any:
        """Resolve and execute the registered event listener."""

        listener_cls = resolve_class(self.listener_path)

        if (not isinstance(listener_cls, type) or not issubclass(listener_cls, EventListener)):
            raise TypeError(
                f"{self.listener_path} is not a valid EventListener."
            )

        listener = listener_cls()

        # Structured event dispatch
        if self.event_path:
            event_cls = resolve_class(self.event_path)

            if (not isinstance(event_cls, type) or not issubclass(event_cls, Event)):
                raise TypeError(
                    f"{self.event_path} is not a valid Event."
                )

            event = event_cls.from_dict(self.event_data)

            return listener.handle(event)

        # Named event dispatch
        return listener.handle(
            self.event_name,
            *self.args,
            **self.kwargs,
        )
