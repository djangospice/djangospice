
from time import sleep

from django.db import IntegrityError, OperationalError, transaction
from django.db.models import F

from ..settings import settings
from ..exceptions import (
    SequenceAllocationError,
    SequenceAlreadyExists,
    SequenceConfigurationError,
    SequenceNotFound,
)

from .base import BaseSequenceBackend


class CounterSequenceBackend(BaseSequenceBackend):
    """
    Database-backed sequence implementation using a counter table.

    Allocation uses atomic compare-and-swap updates. This avoids
    depending on row-level locking and supports SQLite as well as
    databases with row-level locking.

    SequenceRecord stores the definition.
    SequenceState stores the current allocated value.

    The sequence definition must already exist in SequenceRecord.
    """

    name = "counter"

    # ---------------------------------------------------------
    # Record and state lookup
    # ---------------------------------------------------------

    def _record(self, definition):
        from ..models import SequenceRecord
        try:
            record = (
                SequenceRecord.objects.using(self.using)
                .get(
                    database_alias=self.using,
                    sequence_key=definition.key,
                    is_active=True,
                )
            )
        except SequenceRecord.DoesNotExist:
            raise SequenceNotFound(
                f"Sequence '{definition.key}' is not registered "
                f"on database '{self.using}'."
            ) from None

        self._validate_record(record, definition)

        return record

    def _validate_record(self, record, definition):
        """
        Ensure the supplied definition matches persisted metadata.
        """

        fields = (
            "name",
            "start",
            "increment",
            "min_value",
            "max_value",
            "cycle",
            "cache",
        )

        for field in fields:
            expected = getattr(definition, field)
            actual = getattr(record, field)

            if actual != expected:
                raise SequenceConfigurationError(
                    f"Sequence '{definition.key}' has a different "
                    f"persisted configuration for '{field}'."
                )

        if (record.scope or None) != definition.scope:
            raise SequenceConfigurationError(
                f"Sequence '{definition.key}' has a different scope."
            )

    def _state(self, definition):
        from ..models import SequenceState
        try:
            return (
                SequenceState.objects.using(self.using)
                .get(
                    sequence__database_alias=self.using,
                    sequence__sequence_key=definition.key,
                    sequence__is_active=True,
                )
            )
        except SequenceState.DoesNotExist:
            raise SequenceNotFound(
                f"Counter state for sequence '{definition.key}' "
                f"does not exist on database '{self.using}'."
            ) from None

    # ---------------------------------------------------------
    # Lifecycle
    # ---------------------------------------------------------

    def create(self, definition):
        """
        Create the counter state for a registered sequence.

        The initial current_value is NULL. This represents a
        sequence that has not allocated any values yet.
        """
        from ..models import  SequenceState

        record = self._record(definition)

        try:
            with transaction.atomic(using=self.using):
                state, _ = (
                    SequenceState.objects.using(self.using)
                    .get_or_create(
                        sequence=record,
                        defaults={"current_value": None},
                    )
                )

        except IntegrityError as exc:
            # Recheck whether a concurrent initializer created it.
            if SequenceState.objects.using(self.using).filter(
                sequence=record
            ).exists():
                return SequenceState.objects.using(self.using).get(
                    sequence=record
                )

            raise SequenceAlreadyExists(
                f"Counter state for '{definition.key}' "
                "could not be created."
            ) from exc

        return state

    def drop(self, definition):
        """
        Remove the counter state.

        SequenceRecord is managed separately by the registry.
        """
        from ..models import SequenceState

        record = self._record(definition)

        SequenceState.objects.using(self.using).filter(
            sequence=record
        ).delete()

        return True

    def exists(self, definition):
        """
        Check whether the registered sequence has counter state.
        """
        from ..models import SequenceState

        return SequenceState.objects.using(self.using).filter(
            sequence__database_alias=self.using,
            sequence__sequence_key=definition.key,
            sequence__is_active=True,
        ).exists()

    # ---------------------------------------------------------
    # Allocation
    # ---------------------------------------------------------

    def next_value(self, definition):
        values = self.next_values(definition, 1)
        return values[0]

    def next_values(self, definition, count):
        """
        Allocate a consecutive range of sequence values.

        A successful CAS update commits the entire range.
        Concurrent allocators retry when their CAS loses.
        """

        self.validate_definition(definition)

        if type(count) is not int or count < 1:
            raise SequenceAllocationError(
                "count must be a positive integer."
            )

        attempts = self._retry_attempts()
        delay = settings.retry_delay

        for attempt in range(attempts):
            try:
                return self._allocate(definition, count)

            except _ConcurrentAllocationError:
                if attempt == attempts - 1:
                    raise SequenceAllocationError(
                        f"Concurrent allocation retries exhausted "
                        f"for '{definition.key}'."
                    )

            except OperationalError as exc:
                if not self._is_retryable_database_error(exc):
                    raise SequenceAllocationError(
                        f"Database allocation failed for "
                        f"'{definition.key}'."
                    ) from exc

                if attempt == attempts - 1:
                    raise SequenceAllocationError(
                        f"Database allocation retries exhausted "
                        f"for '{definition.key}'."
                    ) from exc

            if delay > 0:
                sleep(delay * (attempt + 1))

        raise SequenceAllocationError(
            f"Allocation failed for '{definition.key}'."
        )

    def _allocate(self, definition, count):
        """
        Perform one atomic allocation attempt.

        The state read and conditional update are performed within
        the same transaction.
        """
        from ..models import SequenceState

        with transaction.atomic(using=self.using):
            state = self._state(definition)

            previous_value = state.current_value

            values, new_current_value = self._calculate_values(
                definition,
                previous_value,
                count,
            )

            queryset = SequenceState.objects.using(
                self.using
            ).filter(pk=state.pk)

            if previous_value is None:
                queryset = queryset.filter(
                    current_value__isnull=True
                )
            else:
                queryset = queryset.filter(
                    current_value=previous_value
                )

            updated = queryset.update(
                current_value=new_current_value,
                updated_at=F("updated_at"),
            )

            if updated != 1:
                raise _ConcurrentAllocationError(
                    f"Concurrent allocation detected for "
                    f"'{definition.key}'."
                )

            return values

    # ---------------------------------------------------------
    # Value calculation
    # ---------------------------------------------------------

    @staticmethod
    def _calculate_values(definition, current_value, count):
        """
        Calculate values while respecting the configured bounds.

        Cycling wraps to min_value when the next value exceeds
        max_value.
        """

        values = []

        next_value = (
            definition.start
            if current_value is None
            else current_value + definition.increment
        )

        for _ in range(count):
            if (
                definition.max_value is not None
                and next_value > definition.max_value
            ):
                if not definition.cycle:
                    raise SequenceAllocationError(
                        f"Sequence '{definition.key}' has reached "
                        "its maximum value."
                    )

                next_value = definition.min_value

            if next_value < definition.min_value:
                raise SequenceAllocationError(
                    f"Sequence '{definition.key}' produced a value "
                    "below its minimum."
                )

            values.append(next_value)
            next_value += definition.increment

        return values, values[-1]

    # ---------------------------------------------------------
    # Inspection
    # ---------------------------------------------------------

    def current_value(self, definition):
        """
        Return the last allocated value.

        Returns None if the sequence has not allocated a value.
        """

        return self._state(definition).current_value

    # ---------------------------------------------------------
    # Reset
    # ---------------------------------------------------------

    def reset(self, definition, value=None):
        """
        Reset the sequence state using compare-and-swap.

        None:
            The next allocation returns definition.start.

        Integer:
            The next allocation returns value + increment.
        """

        self.validate_definition(definition)

        if value is not None:
            if type(value) is not int:
                raise SequenceAllocationError(
                    "Reset value must be an integer."
                )

            if value < definition.min_value:
                raise SequenceAllocationError(
                    "Reset value cannot be below min_value."
                )

            if (
                definition.max_value is not None
                and value > definition.max_value
            ):
                raise SequenceAllocationError(
                    "Reset value cannot exceed max_value."
                )

        attempts = self._retry_attempts()

        for attempt in range(attempts):
            try:
                return self._reset_once(definition, value)

            except _ConcurrentAllocationError:
                if attempt == attempts - 1:
                    raise SequenceAllocationError(
                        f"Could not reset sequence '{definition.key}' "
                        "because concurrent updates continued."
                    )

            except OperationalError as exc:
                if not self._is_retryable_database_error(exc):
                    raise SequenceAllocationError(
                        f"Could not reset sequence '{definition.key}'."
                    ) from exc

                if attempt == attempts - 1:
                    raise SequenceAllocationError(
                        f"Reset retries exhausted for "
                        f"'{definition.key}'."
                    ) from exc

            delay = settings.retry_delay

            if delay > 0:
                sleep(delay * (attempt + 1))

        raise SequenceAllocationError(
            f"Could not reset sequence '{definition.key}'."
        )

    def _reset_once(self, definition, value):
        from ..models import SequenceState
        with transaction.atomic(using=self.using):
            state = self._state(definition)
            previous_value = state.current_value

            queryset = SequenceState.objects.using(
                self.using
            ).filter(pk=state.pk)

            if previous_value is None:
                queryset = queryset.filter(
                    current_value__isnull=True
                )
            else:
                queryset = queryset.filter(
                    current_value=previous_value
                )

            updated = queryset.update(
                current_value=value,
                updated_at=F("updated_at"),
            )

            if updated != 1:
                raise _ConcurrentAllocationError(
                    f"Concurrent reset/allocation detected for "
                    f"'{definition.key}'."
                )

        return value

    # ---------------------------------------------------------
    # Retry helpers
    # ---------------------------------------------------------

    @staticmethod
    def _retry_attempts():
        attempts = settings.retry_attempts

        if type(attempts) is not int or attempts < 1:
            raise SequenceConfigurationError(
                "RETRY_ATTEMPTS must be a positive integer."
            )

        return attempts

    @staticmethod
    def _is_retryable_database_error(exc):
        """
        Identify transient database-lock errors.

        SQLite commonly reports database/table locked errors.
        Other vendors may expose deadlocks or serialization errors.
        """

        message = str(exc).lower()

        retryable_messages = (
            "database is locked",
            "database table is locked",
            "deadlock",
            "serialization failure",
            "could not serialize access",
            "lock wait timeout",
        )

        return any(
            phrase in message
            for phrase in retryable_messages
        )


class _ConcurrentAllocationError(SequenceAllocationError):
    """Internal signal for a failed compare-and-swap operation."""
