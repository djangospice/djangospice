
from .definitions import SequenceDefinition
from .exceptions import (
    SequenceAlreadyExists,
    SequenceConfigurationError,
    SequenceNotFound,
)

from .backends import SequenceBackendFactory


class SequenceService:
    """
    Coordinates sequence definitions, database backends,
    and sequence allocation.

    Each service instance operates against one Django database alias.
    """

    NATIVE_BACKENDS = {"postgresql", "mssql"}

    def __init__(self, using="default"):
        self.using = using

        from .registry import SequenceRegistry
        self.registry = SequenceRegistry(using=using)

    # ---------------------------------------------------------
    # Definition management
    # ---------------------------------------------------------

    def register(self, definition=None, **kwargs):
        """
        Register a sequence definition without creating its
        physical database sequence.

        Existing definitions retain their persisted backend.
        """

        definition = self._coerce_definition(definition, **kwargs)

        existing = self._get_record_or_none(definition.name, definition.scope)

        if existing is not None:
            self._assert_definition_matches(existing, definition)

            return self.registry.register(
                definition,
                resolved_backend=existing.backend,
            )

        backend = self._resolve_backend(definition)

        return self.registry.register(
            definition,
            resolved_backend=self._backend_type(backend),
        )

    def definition(self, name, scope=None):
        return self.registry.get(name, scope)

    def record(self, name, scope=None):
        return self.registry.get_record(name, scope)

    # ---------------------------------------------------------
    # Physical sequence lifecycle
    # ---------------------------------------------------------

    def create(self, definition=None, **kwargs):
        """
        Register the definition and initialize its physical backend.

        Existing definitions retain their persisted backend.
        """

        definition = self._coerce_definition(definition, **kwargs)

        existing = self._get_record_or_none(
            definition.name,
            definition.scope,
            include_inactive=True,
        )

        if existing is not None:
            self._assert_definition_matches(existing, definition)

            if not existing.is_active:
                raise SequenceConfigurationError(
                    f"Sequence '{definition.key}' is inactive. "
                    "Reactivate it before creating or allocating values."
                )

            backend = self._backend_for_record(existing)

            if not backend.exists(definition):
                backend.create(definition)

            return definition

        backend = self._resolve_backend(definition)
        resolved_backend = self._backend_type(backend)

        # Persist metadata before initializing the physical backend.
        self.registry.register(
            definition,
            resolved_backend=resolved_backend,
        )

        if not backend.exists(definition):
            backend.create(definition)

        return definition

    def initialize(self, definitions):
        """
        Initialize multiple definitions.

        Duplicate keys with conflicting definitions are rejected
        before any physical sequence is initialized.
        """

        definitions = tuple(
            self._coerce_definition(definition)
            for definition in definitions
        )

        seen = {}

        for definition in definitions:
            if definition.key in seen:
                if not seen[definition.key].matches(definition):
                    raise SequenceConfigurationError(
                        f"Conflicting definitions supplied for "
                        f"'{definition.key}'."
                    )

            seen[definition.key] = definition

        initialized = []

        for definition in seen.values():
            initialized.append(self.create(definition))

        return tuple(initialized)

    def exists(self, name, scope=None):
        """
        Check whether the registered sequence has a physical backend.
        """

        record, definition, backend = self._get_sequence(
            name,
            scope,
        )

        return backend.exists(definition)

    def is_registered(self, name, scope=None):
        return self.registry.exists(name, scope)

    def unregister(
        self,
        name,
        scope=None,
        *,
        drop=False,
        delete=False,
    ):
        """
        Unregister a sequence definition.

        drop:
            Drop the physical database sequence first.

        delete:
            Permanently delete metadata.
            Otherwise, mark it inactive.
        """

        record, definition, backend = self._get_sequence(
            name,
            scope,
        )

        if drop and backend.exists(definition):
            backend.drop(definition)

        return self.registry.unregister(
            name,
            scope,
            delete=delete,
        )

    def delete(self, name, scope=None):
        """
        Drop the physical sequence and permanently remove metadata.
        """

        return self.unregister(
            name,
            scope,
            drop=True,
            delete=True,
        )

    # ---------------------------------------------------------
    # Value allocation
    # ---------------------------------------------------------

    def next_value(self, name, scope=None):
        record, definition, backend = self._get_sequence(
            name,
            scope,
        )

        self._ensure_physical_sequence(
            definition,
            backend,
        )

        return backend.next_value(definition)

    def next_values(self, name, count, scope=None):
        if type(count) is not int or count < 1:
            raise SequenceConfigurationError(
                "count must be a positive integer."
            )

        record, definition, backend = self._get_sequence(
            name,
            scope,
        )

        self._ensure_physical_sequence(
            definition,
            backend,
        )

        return backend.next_values(definition, count)

    # ---------------------------------------------------------
    # Inspection and reset
    # ---------------------------------------------------------

    def current_value(self, name, scope=None):
        record, definition, backend = self._get_sequence(
            name,
            scope,
        )

        self._ensure_physical_sequence(
            definition,
            backend,
        )

        return backend.current_value(definition)

    def reset(self, name, value=None, scope=None):
        record, definition, backend = self._get_sequence(
            name,
            scope,
        )

        self._ensure_physical_sequence(
            definition,
            backend,
        )

        self._validate_reset_value(definition, value)

        backend.reset(definition, value)

        return value

    def reactivate(self, name, scope=None):
        """
        Reactivate a previously unregistered sequence.

        The physical backend must still exist or be explicitly
        initialized afterward.
        """

        definition = self.registry.reactivate(name, scope)

        return definition

    # ---------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------

    @staticmethod
    def _coerce_definition(definition=None, **kwargs):
        if definition is None:
            try:
                return SequenceDefinition(**kwargs)
            except (TypeError, ValueError) as exc:
                raise SequenceConfigurationError(str(exc)) from exc

        if kwargs:
            raise SequenceConfigurationError(
                "Pass either a SequenceDefinition or keyword "
                "arguments, not both."
            )

        if not isinstance(definition, SequenceDefinition):
            raise SequenceConfigurationError(
                "definition must be a SequenceDefinition instance."
            )

        return definition

    def _resolve_backend(self, definition):
        return SequenceBackendFactory.create(
            using=self.using,
            definition=definition,
        )

    @classmethod
    def _backend_type(cls, backend):
        if backend.name in cls.NATIVE_BACKENDS:
            return "native"

        return "counter"

    def _backend_for_record(self, record):
        return SequenceBackendFactory.create(
            using=self.using,
            backend=record.backend,
        )

    def _get_sequence(self, name, scope=None):
        record = self.registry.get_record(name, scope)

        definition = self.registry.to_definition(record)
        backend = self._backend_for_record(record)

        return record, definition, backend

    def _get_record_or_none(
        self,
        name,
        scope=None,
        *,
        include_inactive=False,
    ):
        queryset = self.registry.queryset.filter(
            database_alias=self.using,
            sequence_key=self.registry._make_key(name, scope),
        )

        if not include_inactive:
            queryset = queryset.filter(is_active=True)

        return queryset.first()

    @staticmethod
    def _assert_definition_matches(record, definition):
        from .registry import SequenceRegistry
        existing = SequenceRegistry.to_definition(record)

        if not existing.matches(definition):
            raise SequenceAlreadyExists(
                f"Sequence '{definition.key}' already exists "
                "with a different definition."
            )

    @staticmethod
    def _validate_reset_value(definition, value):
        if value is None:
            return

        if type(value) is not int:
            raise SequenceConfigurationError(
                "Reset value must be an integer."
            )

        if value < definition.min_value:
            raise SequenceConfigurationError(
                "Reset value cannot be below min_value."
            )

        if (
            definition.max_value is not None
            and value > definition.max_value
        ):
            raise SequenceConfigurationError(
                "Reset value cannot exceed max_value."
            )

    def _ensure_physical_sequence(self, definition, backend):
        if not backend.exists(definition):
            raise SequenceNotFound(
                f"Physical sequence '{definition.key}' "
                f"does not exist on database '{self.using}'."
            )


