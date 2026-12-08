from abc import ABC, abstractmethod


class EventSubscriber(ABC):
    """Groups multiple event listeners under one subscriber."""

    @abstractmethod
    def subscribe(self) -> None:
        """Register event-to-listener bindings."""
        raise NotImplementedError
