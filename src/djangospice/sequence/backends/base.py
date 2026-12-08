
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from django.db import connections

if TYPE_CHECKING:
    from ..definitions import SequenceDefinition


class BaseSequenceBackend(ABC):
    """
    Abstract interface for Djangospice sequence backends.

    Database-specific implementations must provide the same
    sequence operations.
    """

    name = "base"

    def __init__(self, using: str = "default"):
        self.using = using

    @property
    def connection(self):
        return connections[self.using]

    @property
    def vendor(self) -> str:
        return self.connection.vendor

    # ---------------------------------------------------------
    # Lifecycle
    # ---------------------------------------------------------

    @abstractmethod
    def create(self, definition: SequenceDefinition) -> None:
        """
        Create a database sequence or initialize counter storage.
        """
        raise NotImplementedError

    @abstractmethod
    def drop(self, definition: SequenceDefinition) -> None:
        """
        Remove the database sequence or its counter record.
        """
        raise NotImplementedError

    @abstractmethod
    def exists(self, definition: SequenceDefinition) -> bool:
        """
        Determine whether a sequence exists.
        """
        raise NotImplementedError

    # ---------------------------------------------------------
    # Allocation
    # ---------------------------------------------------------

    @abstractmethod
    def next_value(self, definition: SequenceDefinition) -> int:
        """
        Allocate and return the next sequence value.
        """
        raise NotImplementedError

    @abstractmethod
    def next_values(self, definition: SequenceDefinition, count: int) -> list[int]:
        """
        Allocate a consecutive range of sequence values.
        """
        raise NotImplementedError

    # ---------------------------------------------------------
    # Inspection
    # ---------------------------------------------------------

    @abstractmethod
    def current_value(self, definition: SequenceDefinition) -> int | None:
        """
        Return the last allocated value.

        Return None if no value has been allocated.
        """
        raise NotImplementedError

    # ---------------------------------------------------------
    # Administration
    # ---------------------------------------------------------

    @abstractmethod
    def reset(self, definition: SequenceDefinition, value: int | None = None ) -> None:
        """
        Reset the sequence.

        The next allocated value must be:
            definition.start, when value is None.
            value + definition.increment, otherwise.
        """
        raise NotImplementedError

    def validate_definition(self, definition: SequenceDefinition) -> None:
        """
        Validate that the definition is compatible with
        this backend.
        """

        if definition.increment < 1:
            raise ValueError(
                "Sequence increment must be positive."
            )

        if definition.start < definition.min_value:
            raise ValueError(
                "Sequence start cannot be less than minimum."
            )

    def close(self) -> None:
        """
        Optional backend cleanup.

        Database connections are managed by Django.
        """
        pass
