
from importlib import import_module

from django.db import connections

from ..settings import settings
from ..exceptions import UnsupportedSequenceBackend
from .counter import CounterSequenceBackend
from .conf import NATIVE_BACKENDS, COUNTER_BACKENDS


class SequenceBackendFactory:
    """
    Resolves the appropriate sequence backend for a Django database.

    Backend strategies:
        - auto
        - native
        - counter

    Native implementations:
        - PostgreSQL
        - Microsoft SQL Server

    Counter implementations:
        - MySQL
        - SQLite
        - Generic counter fallback for other database engines
    """

    VENDOR_ALIASES = {
        "mssql": "mssql",
        "postgresql": "postgresql",
        "mysql": "mysql",
        "sqlite": "sqlite",
    }

    # ---------------------------------------------------------
    # Public factory
    # ---------------------------------------------------------

    @classmethod
    def create(
        cls,
        using="default",
        definition=None,
        backend=None,
    ):
        """
        Create a sequence backend instance.

        Resolution priority:
            1. Explicit backend argument
            2. SequenceDefinition.backend
            3. DJANGOSPICE_SEQUENCES.BACKEND
            4. Automatic database vendor detection

        Supported strategy values:
            auto
            native
            counter

        Explicit vendor values are also accepted:
            postgresql
            mssql
            mysql
            sqlite
        """

        connection = connections[using]

        requested = backend

        if requested is None and definition is not None:
            requested = definition.backend

        if requested is None:
            requested = settings.backend

        if requested is None:
            requested = "auto"

        if not isinstance(requested, str):
            raise UnsupportedSequenceBackend(
                f"Invalid sequence backend configuration: {requested!r}."
            )

        requested = requested.strip().lower()

        if requested in ("", "auto"):
            return cls._automatic_backend(
                connection=connection,
                using=using,
            )

        if requested == "native":
            return cls._native_backend(
                vendor=connection.vendor,
                using=using,
            )

        if requested == "counter":
            return cls._counter_backend(
                vendor=connection.vendor,
                using=using,
            )

        # Explicit native vendor backend.
        native = cls._get_backend_config(
            NATIVE_BACKENDS,
            requested,
        )

        if native is not None:
            if cls._normalize_vendor(requested) != cls._normalize_vendor(
                connection.vendor
            ):
                raise UnsupportedSequenceBackend(
                    f"Native backend '{requested}' cannot be used "
                    f"with database vendor '{connection.vendor}'."
                )

            return cls._load_backend(native, using)

        # Explicit counter vendor backend.
        counter = cls._get_backend_config(
            COUNTER_BACKENDS,
            requested,
        )

        if counter is not None:
            if cls._normalize_vendor(requested) != cls._normalize_vendor(
                connection.vendor
            ):
                raise UnsupportedSequenceBackend(
                    f"Counter backend '{requested}' cannot be used "
                    f"with database vendor '{connection.vendor}'."
                )

            return cls._load_backend(counter, using)

        raise UnsupportedSequenceBackend(
            f"Unknown sequence backend: '{requested}'."
        )

    # ---------------------------------------------------------
    # Automatic resolution
    # ---------------------------------------------------------

    @classmethod
    def _automatic_backend(cls, connection, using):
        vendor = connection.vendor

        if settings.use_native:
            native = cls._get_backend_config(
                NATIVE_BACKENDS,
                vendor,
            )

            if native is not None:
                return cls._load_backend(native, using)

        return cls._counter_backend(
            vendor=vendor,
            using=using,
        )

    # ---------------------------------------------------------
    # Native backend resolution
    # ---------------------------------------------------------

    @classmethod
    def _native_backend(cls, vendor, using):
        backend = cls._get_backend_config(
            NATIVE_BACKENDS,
            vendor,
        )

        if backend is None:
            raise UnsupportedSequenceBackend(
                f"Database vendor '{vendor}' does not have a "
                "supported native sequence backend."
            )

        return cls._load_backend(backend, using)

    # ---------------------------------------------------------
    # Counter backend resolution
    # ---------------------------------------------------------

    @classmethod
    def _counter_backend(cls, vendor, using):
        """
        Resolve the vendor-specific counter backend.

        Falls back to the generic counter implementation when
        the database vendor has no specialized implementation.
        """

        backend = cls._get_backend_config(
            COUNTER_BACKENDS,
            vendor,
        )

        if backend is None:
            return CounterSequenceBackend(using=using)

        return cls._load_backend(backend, using)

    # ---------------------------------------------------------
    # Vendor normalization
    # ---------------------------------------------------------

    @classmethod
    def _normalize_vendor(cls, vendor):
        if not isinstance(vendor, str):
            return vendor

        vendor = vendor.strip().lower()

        return cls.VENDOR_ALIASES.get(vendor, vendor)

    @classmethod
    def _get_backend_config(cls, mapping, vendor):
        """
        Retrieve a backend configuration regardless of whether
        SQL Server is registered as 'mssql' or 'microsoft'.
        """

        normalized = cls._normalize_vendor(vendor)

        for key, backend in mapping.items():
            if cls._normalize_vendor(key) == normalized:
                return backend

        return None

    # ---------------------------------------------------------
    # Backend loading
    # ---------------------------------------------------------

    @staticmethod
    def _load_backend(backend, using):
        """
        Dynamically load and instantiate a backend class.

        Expected configuration:
            (
                "djangospice.db.sequences.backends.postgresql",
                "PostgreSQLSequenceBackend",
            )
        """

        try:
            module_path, class_name = backend

            module = import_module(module_path)
            backend_class = getattr(module, class_name)

        except (ImportError, AttributeError, TypeError, ValueError) as exc:
            raise UnsupportedSequenceBackend(
                f"Could not load sequence backend configuration: "
                f"{backend!r}."
            ) from exc

        return backend_class(using=using)


# -------------------------------------------------------------
# Convenience function
# -------------------------------------------------------------

def get_sequence_backend(using="default", definition=None, backend=None):
    """
    Convenience function for resolving a sequence backend.
    """

    return SequenceBackendFactory.create(
        using=using,
        definition=definition,
        backend=backend,
    )
