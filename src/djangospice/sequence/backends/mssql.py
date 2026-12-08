
import hashlib

from django.db import DatabaseError

from .base import BaseSequenceBackend
from ..exceptions import (
    SequenceAlreadyExists,
    SequenceAllocationError,
    SequenceNotFound,
)


class MSSQLSequenceBackend(BaseSequenceBackend):
    """
    Native Microsoft SQL Server sequence implementation.

    Uses SQL Server native sequence objects for concurrency-safe
    allocation.

    Sequence objects are created in the configured schema.
    """

    name = "mssql"

    # Default SQL Server schema.
    schema = "dbo"

    # SQL Server BIGINT maximum.
    BIGINT_MAX = 9223372036854775807

    # ---------------------------------------------------------
    # Naming
    # ---------------------------------------------------------

    def _physical_name(self, definition):
        """
        Generate a deterministic SQL Server sequence name.

        Hashing avoids SQL identifier length limitations and
        prevents unsafe logical names from entering SQL.
        """

        digest = hashlib.sha256(
            definition.key.encode("utf-8")
        ).hexdigest()[:32]

        return f"djsp_seq_{digest}"

    def _quoted_name(self, definition):
        """
        Return a schema-qualified and quoted identifier.
        """

        quote = self.connection.ops.quote_name

        return (
            f"{quote(self.schema)}."
            f"{quote(self._physical_name(definition))}"
        )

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
            if value > self.BIGINT_MAX:
                raise ValueError(
                    f"Sequence {field} exceeds SQL Server BIGINT limits."
                )

        if definition.increment > self.BIGINT_MAX:
            raise ValueError(
                "Sequence increment exceeds SQL Server BIGINT limits."
            )

        if definition.start < definition.min_value:
            raise ValueError(
                "Sequence start cannot be less than its minimum value."
            )

        if (
            definition.max_value is not None
            and definition.start > definition.max_value
        ):
            raise ValueError(
                "Sequence start cannot exceed its maximum value."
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
                f"Could not create SQL Server sequence "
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
                f"Could not drop SQL Server sequence "
                f"'{definition.key}'."
            ) from exc

    # ---------------------------------------------------------
    # Inspection
    # ---------------------------------------------------------

    def exists(self, definition):
        physical_name = self._physical_name(definition)

        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 1
                FROM sys.sequences
                WHERE name = %s
                  AND schema_id = SCHEMA_ID(%s)
                """,
                [
                    physical_name,
                    self.schema,
                ],
            )

            return cursor.fetchone() is not None

    def current_value(self, definition):
        physical_name = self._physical_name(definition)

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT current_value
                    FROM sys.sequences
                    WHERE name = %s
                      AND schema_id = SCHEMA_ID(%s)
                    """,
                    [
                        physical_name,
                        self.schema,
                    ],
                )

                row = cursor.fetchone()

                if row is None:
                    raise SequenceNotFound(
                        f"Sequence '{definition.key}' does not exist."
                    )

                return row[0]

        except SequenceNotFound:
            raise

        except DatabaseError as exc:
            raise SequenceAllocationError(
                f"Could not inspect SQL Server sequence "
                f"'{definition.key}'."
            ) from exc

    # ---------------------------------------------------------
    # Allocation
    # ---------------------------------------------------------

    def next_value(self, definition):
        name = self._quoted_name(definition)

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT NEXT VALUE FOR {name}"
                )

                return cursor.fetchone()[0]

        except DatabaseError as exc:
            raise SequenceAllocationError(
                f"Could not allocate value from SQL Server sequence "
                f"'{definition.key}'."
            ) from exc

    def next_values(self, definition, count):
        """
        Allocate multiple sequence values in one SQL statement.

        The VALUES table provides the required number of rows.
        """

        if type(count) is not int or count < 1:
            raise ValueError(
                "Count must be a positive integer."
            )

        name = self._quoted_name(definition)

        rows = ", ".join(
            "(%s)" for _ in range(count)
        )

        params = list(range(count))

        sql = f"""
            SELECT NEXT VALUE FOR {name}
            FROM (VALUES {rows}) AS allocation(n)
            ORDER BY allocation.n
        """

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(sql, params)

                return [
                    row[0]
                    for row in cursor.fetchall()
                ]

        except DatabaseError as exc:
            raise SequenceAllocationError(
                f"Could not allocate {count} values from SQL Server "
                f"sequence '{definition.key}'."
            ) from exc

    # ---------------------------------------------------------
    # Reset
    # ---------------------------------------------------------

    def reset(self, definition, value=None):
        """
        Reset the sequence.

        value=None:
            The next allocation starts at definition.start.

        value=N:
            Treat N as the last allocated value. The next
            allocation follows the configured increment.
        """

        self.validate_definition(definition)

        if value is None:
            restart_value = definition.start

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

            restart_value = value + definition.increment

            if (
                definition.max_value is not None
                and restart_value > definition.max_value
            ):
                if definition.cycle:
                    restart_value = definition.min_value
                else:
                    raise ValueError(
                        "Reset would place the next sequence value "
                        "beyond its maximum."
                    )

        name = self._quoted_name(definition)

        try:
            with self.connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    ALTER SEQUENCE {name}
                    RESTART WITH {restart_value}
                    """
                )

        except DatabaseError as exc:
            raise SequenceAllocationError(
                f"Could not reset SQL Server sequence "
                f"'{definition.key}'."
            ) from exc
