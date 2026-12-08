from abc import ABC, abstractmethod
from typing import  Any


class EventListener(ABC):
    """
    Base class for handling a specific event.
    """

    @abstractmethod
    def handle(self, event: Any, *args, **kwargs) -> None:
        """Handle an event."""
        raise NotImplementedError
   
