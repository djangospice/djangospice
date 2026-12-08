
from django.db import connections, IntegrityError, transaction

from .definitions import SequenceDefinition
from .exceptions import (
    SequenceAlreadyExists,
    SequenceConfigurationError,
    SequenceNotFound,
)

from .enums import Vendor

class SequenceRegistry:
    """
    Database-backed registry for sequence definitions.

    The registry manages persistent sequence metadata.

    It does not create, alter, allocate, or drop physical
    database sequences. Those responsibilities belong to
    SequenceService and the selected backend.
    """

    BACKEND_CHOICES = {
        "native",
        "counter",
    }

    VENDOR_MAP = {
        "postgresql": Vendor.POSTGRESQL,
        "mssql": Vendor.MSSQL,
        "mysql": Vendor.MYSQL,
        "sqlite": Vendor.SQLITE,
    }

    def __init__(self, using="default"):
        self.using = using

    # ---------------------------------------------------------
    # Database
    # ---------------------------------------------------------

    @property
    def connection(self):
        return connections[self.using]

    @property
    def vendor(self):
        return self.VENDOR_MAP.get(
            self.connection.vendor,
            Vendor.OTHER,
        )

    @property
    def queryset(self):
        from .models import SequenceRecord
        return SequenceRecord.objects.using(self.using)

    # ---------------------------------------------------------
    # Registration
    # ---------------------------------------------------------

    def register(
        self,
        definition,
        *,
        resolved_backend,
        replace=False,
    ):
        """
        Persist a sequence definition.

        Existing matching active definitions are returned.

        Inactive definitions cannot be reactivated implicitly.
        """

        self._validate_definition(definition)
        self._validate_backend(resolved_backend)

        defaults = self._definition_fields(
            definition,
            resolved_backend=resolved_backend,
        )

        with transaction.atomic(using=self.using):
            record = self._get_record_or_none(
                definition.name,
                definition.scope,
                include_inactive=True,
            )

            if record is not None:
                return self._handle_existing(
                    record,
                    definition,
                    resolved_backend,
                    defaults,
                    replace=replace,
                )

            try:
                self.queryset.create(
                    database_alias=self.using,
                    sequence_key=definition.key,
                    **defaults,
                )

            except IntegrityError:
                # A concurrent registration may have created it.
                record = self._get_record_or_none(
                    definition.name,
                    definition.scope,
                    include_inactive=True,
                )

                if record is None:
                    raise

                return self._handle_existing(
                    record,
                    definition,
                    resolved_backend,
                    defaults,
                    replace=replace,
                )

        return definition

    def _handle_existing(
        self,
        record,
        definition,
        resolved_backend,
        defaults,
        *,
        replace,
    ):
        if not record.is_active:
            raise SequenceConfigurationError(
                f"Sequence '{definition.key}' is inactive. "
                "Explicit reactivation is required."
            )

        existing_definition = self.to_definition(record)

        if existing_definition.matches(definition):
            if record.backend != resolved_backend:
                raise SequenceConfigurationError(
                    f"Sequence '{definition.key}' is registered "
                    f"with backend '{record.backend}', not "
                    f"'{resolved_backend}'."
                )

            return existing_definition

        if not replace:
            raise SequenceAlreadyExists(
                f"Sequence '{definition.key}' already exists "
                "with a different definition."
            )

        raise SequenceConfigurationError(
            "Definition replacement is not supported through "
            "the registry. Use a dedicated sequence alteration "
            "operation that coordinates metadata and backend state."
        )

    # ---------------------------------------------------------
    # Retrieval
    # ---------------------------------------------------------

    def get(self, name, scope=None):
        record = self.get_record(name, scope)

        return self.to_definition(record)

    def get_record(self, name, scope=None):
        record = self._get_record_or_none(name, scope)

        if record is None:
            key = self._make_key(name, scope)

            raise SequenceNotFound(
                f"Sequence '{key}' is not registered "
                f"on database '{self.using}'."
            )

        return record

    def get_record_including_inactive(self, name, scope=None):
        """
        Retrieve a record regardless of its active status.

        Intended for administrative lifecycle operations.
        """

        record = self._get_record_or_none(
            name,
            scope,
            include_inactive=True,
        )

        if record is None:
            key = self._make_key(name, scope)

            raise SequenceNotFound(
                f"Sequence '{key}' does not exist "
                f"on database '{self.using}'."
            )

        return record

    def get_or_none(self, name, scope=None):
        record = self._get_record_or_none(name, scope)

        if record is None:
            return None

        return self.to_definition(record)

    # ---------------------------------------------------------
    # Reactivation
    # ---------------------------------------------------------

    def reactivate(self, name, scope=None):
        """
        Explicitly reactivate an existing sequence definition.

        This does not create or reset its physical backend.
        """

        with transaction.atomic(using=self.using):
            record = self.get_record_including_inactive(name, scope)

            if record.is_active:
                return self.to_definition(record)

            self.queryset.filter(pk=record.pk).update(
                is_active=True,
            )

        return self.get(name, scope)

    # ---------------------------------------------------------
    # Removal
    # ---------------------------------------------------------

    def unregister(self, name, scope=None, *, delete=False):
        """
        Unregister a sequence definition.

        delete=False:
            Mark the record inactive.

        delete=True:
            Permanently delete the metadata record.
        """

        with transaction.atomic(using=self.using):
            record = self.get_record(name, scope)

            if delete:
                record.delete(using=self.using)
            else:
                self.queryset.filter(pk=record.pk).update(
                    is_active=False,
                )

        return True

    # ---------------------------------------------------------
    # Inspection
    # ---------------------------------------------------------

    def exists(self, name, scope=None):
        key = self._make_key(name, scope)

        return self.queryset.filter(
            database_alias=self.using,
            sequence_key=key,
            is_active=True,
        ).exists()

    def all(self, *, include_inactive=False):
        queryset = self._base_queryset(
            include_inactive=include_inactive,
        )

        return tuple(
            self.to_definition(record)
            for record in queryset.order_by("name", "scope")
        )

    def all_records(self, *, include_inactive=False):
        return self._base_queryset(
            include_inactive=include_inactive,
        ).order_by("name", "scope")

    def clear(self, *, delete=False):
        """
        Clear definitions belonging to this database alias.

        By default, records are marked inactive.
        """

        queryset = self.queryset.filter(
            database_alias=self.using,
        )

        if delete:
            return queryset.delete()

        return queryset.update(is_active=False)

    # ---------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------

    def _base_queryset(self, *, include_inactive=False):
        queryset = self.queryset.filter(
            database_alias=self.using,
        )

        if not include_inactive:
            queryset = queryset.filter(is_active=True)

        return queryset

    def _get_record_or_none(
        self,
        name,
        scope=None,
        *,
        include_inactive=False,
    ):
        queryset = self.queryset.filter(
            database_alias=self.using,
            sequence_key=self._make_key(name, scope),
        )

        if not include_inactive:
            queryset = queryset.filter(is_active=True)

        return queryset.first()

    def _definition_fields(self, definition, *, resolved_backend):
        return {
            "name": definition.name,
            "scope": definition.scope or "",
            "requested_backend": definition.backend,
            "backend": resolved_backend,
            "vendor": self.vendor,
            "start": definition.start,
            "increment": definition.increment,
            "min_value": definition.min_value,
            "max_value": definition.max_value,
            "cycle": definition.cycle,
            "cache": definition.cache,
            "is_active": True,
        }

    @staticmethod
    def _validate_definition(definition):
        if not isinstance(definition, SequenceDefinition):
            raise SequenceConfigurationError(
                "definition must be a SequenceDefinition instance."
            )

    @classmethod
    def _validate_backend(cls, resolved_backend):
        if resolved_backend not in cls.BACKEND_CHOICES:
            raise SequenceConfigurationError(
                f"Unsupported resolved backend: {resolved_backend}"
            )

    @staticmethod
    def _make_key(name, scope=None):
        return f"{scope}:{name}" if scope else name

    @staticmethod
    def to_definition(record):
        return SequenceDefinition(
            name=record.name,
            scope=record.scope or None,
            start=record.start,
            increment=record.increment,
            min_value=record.min_value,
            max_value=record.max_value,
            cycle=record.cycle,
            cache=record.cache,
            backend=record.requested_backend,
        )
