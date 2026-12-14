from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from ..enums import ScheduleType
from ..definition import TaskDefinition
from ..dispatch import DispatchContext, DispatchResult


class ScheduleTypeAdapter(ABC):
    """
    Base class for scheduled adapters.

    Each adapter handles one type and translates a scheduled
    definition into an executable dispatch operation.
    """

    schedule_type: ClassVar[ScheduleType]

    @abstractmethod
    def dispatch(self, definition: TaskDefinition, context: DispatchContext) -> DispatchResult:
        """
        Dispatch a scheduled task.

        Args:
            definition: Scheduled task definition.
            context: Context for the current occurrence.

        Returns:
            DispatchResult describing the dispatch operation.
        """
        raise NotImplementedError

    def supports(self, definition: TaskDefinition) -> bool:
        return definition.schedule_type == self.schedule_type

    def validate(self, definition: TaskDefinition) -> None:

        if not self.supports(definition):
            raise TypeError(
                f"{self.__class__.__name__} cannot handle "
                f"schedule type '{definition.schedule_type}'. "
                f"Expected '{self.schedule_type}'."
            )

