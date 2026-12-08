
import hashlib

from django.db import DatabaseError

from .base import BaseSequenceBackend
from ..exceptions import (
    SequenceAlreadyExists,
    SequenceAllocationError,
    SequenceNotFound,
)


class PostgreSQLSequenceBackend(BaseSequenceBackend):
    """
    Native PostgreSQL sequence implementation.

    Physical sequence names are generated from logical sequence keys.

    Sequence objects are created in the configured PostgreSQL schema.
    When no schema is configured, the connection's current schema is used.
    """

    name = "postgresql"

    schema = None

    BIGINT_MIN = -9223372036854775808
    BIGINT_MAX = 9223372036854775807

    # ---------------------------------------------------------
    # Naming and schema resolution
    # ---------------------------------------------------------

    def _physical_name(self, definition):
        digest = hashlib.sha256(
            definition.key.encode("utf-8")
        ).hexdigest()[:32]

        return f"djsp_seq_{digest}"

    def _schema_name(self):
        """
        Resolve the configured schema or PostgreSQL current schema.
        """

        if self.schema:
            return self.schema

        with self.connection.cursor() as cursor:
            cursor.execute("SELECT current_schema()")
            schema = cursor.fetchone()[0]

        if not schema:
            raise SequenceAllocationError(
                "Could not determine the current PostgreSQL schema."
            )

        return schema

    def _quoted_name(self, definition):
        """
        Return a schema-qualified, quoted sequence identifier.
        """

        quote = self.connection.ops.quote_name

        return (
            f"{quote(self._schema_name())}."
            f"{quote(self._physical_name(definition))}"
        )

    def _regclass_name(self, definition):
        """
        Return a safely quoted name suitable for regclass resolution.
        """

        return self._quoted_name(definition)

    # ---------------------------------------------------------
    # Validation
    # ---------------------------------------------------------

    def validate_definition(self, definition):
        super().validate_definition(definition)

        values = {
            "start": definition.start,
            "increment": definition.increment,
            "min_value": definition.min_value,
        }

        if definition.max_value is not None:
            values["max_value"] = definition.max_value

        for field, value in values.items():
            if not self.BIGINT_MIN <= value <= self.BIGINT_MAX:
                raise ValueError(
                    f"Sequence {field} exceeds PostgreSQL BIGINT limits."
                )

        if definition.cache > self.BIGINT_MAX:
            raise ValueError(
                "Sequence cache exceeds PostgreSQL BIGINT limits."
            )

    # ---------------------------------------------------------
    # Creation
    # ---------------------------------------------------------

    def create(self, definition):
        self.validate_definition(definition)

        name = self._quoted_name(definition)

        max_value = (
            f"MAXVALUE {definition.max_value}"
            if definition.max_value is not None
            else "NO MAXVALUE"
        )

        cycle = "CYCLE" if definition.cycle else "NO CYCLE"

        # These values are integers validated above, not user-supplied
        # SQL fragments. PostgreSQL CREATE SEQUENCE uses literal options.
        sql = f"""
            CREATE SEQUENCE {name}
            AS BIGINT
            START WITH {definition.start}
            INCREMENT BY {definition.increment}
            MINVALUE {definition.min_value}
            {max_value}
            {cycle}
            CACHE {definition.cache}
        """

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(sql)

        except DatabaseError as exc:
            if self.exists(definition):
                raise SequenceAlreadyExists(
                    f"Sequence '{definition.key}' already exists."
                ) from exc

            raise SequenceAllocationError(
                f"Could not create PostgreSQL sequence "
                f"'{definition.key}'."
            ) from exc

    # ---------------------------------------------------------
    # Removal
    # ---------------------------------------------------------

    def drop(self, definition):
        if not self.exists(definition):
            raise SequenceNotFound(
                f"Sequence '{definition.key}' does not exist."
            )

        name = self._quoted_name(definition)

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(
                    f"DROP SEQUENCE {name}"
                )

        except DatabaseError as exc:
            raise SequenceAllocationError(
                f"Could not drop PostgreSQL sequence "
                f"'{definition.key}'."
            ) from exc

    # ---------------------------------------------------------
    # Inspection
    # ---------------------------------------------------------

    def exists(self, definition):
        physical_name = self._physical_name(definition)
        schema_name = self._schema_name()

        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM pg_class c
                    JOIN pg_namespace n
                        ON n.oid = c.relnamespace
                    WHERE c.relkind = 'S'
                      AND c.relname = %s
                      AND n.nspname = %s
                )
                """,
                [
                    physical_name,
                    schema_name,
                ],
            )

            return cursor.fetchone()[0]

    def current_value(self, definition):
        if not self.exists(definition):
            raise SequenceNotFound(
                f"Sequence '{definition.key}' does not exist."
            )

        name = self._quoted_name(definition)

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT last_value, is_called FROM {name}"
                )

                last_value, is_called = cursor.fetchone()

                return last_value if is_called else None

        except DatabaseError as exc:
            raise SequenceAllocationError(
                f"Could not inspect PostgreSQL sequence "
                f"'{definition.key}'."
            ) from exc

    # ---------------------------------------------------------
    # Allocation
    # ---------------------------------------------------------

    def next_value(self, definition):
        return self.next_values(definition, 1)[0]

    def next_values(self, definition, count):
        if type(count) is not int or count < 1:
            raise ValueError(
                "Count must be a positive integer."
            )

        name = self._regclass_name(definition)

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT nextval(%s::regclass)
                    FROM generate_series(1, %s)
                    """,
                    [
                        name,
                        count,
                    ],
                )

                return [
                    row[0]
                    for row in cursor.fetchall()
                ]

        except DatabaseError as exc:
            raise SequenceAllocationError(
                f"Could not allocate {count} values from PostgreSQL "
                f"sequence '{definition.key}'."
            ) from exc

    # ---------------------------------------------------------
    # Reset
    # ---------------------------------------------------------

    def reset(self, definition, value=None):
        """
        Reset the sequence.

        value=None:
            The next allocation returns definition.start.

        value=N:
            N is treated as the last allocated value.
            The next allocation follows the configured increment.
        """

        self.validate_definition(definition)

        if value is None:
            reset_value = definition.start
            is_called = False

        else:
            if type(value) is not int:
                raise ValueError(
                    "Reset value must be an integer."
                )

            if value < definition.min_value:
                raise ValueError(
                    "Reset value cannot be below the sequence minimum."
                )

            if (
                definition.max_value is not None
                and value > definition.max_value
            ):
                raise ValueError(
                    "Reset value cannot exceed the sequence maximum."
                )

            reset_value = value
            is_called = True

        name = self._regclass_name(definition)

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT setval(
                        %s::regclass,
                        %s,
                        %s
                    )
                    """,
                    [
                        name,
                        reset_value,
                        is_called,
                    ],
                )

        except DatabaseError as exc:
            raise SequenceAllocationError(
                f"Could not reset PostgreSQL sequence "
                f"'{definition.key}'."
            ) from exc
