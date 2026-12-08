
from __future__ import annotations

import logging
from typing import Any, ClassVar

import django_tables2 as tables

from django.db import models

from djangospice.queue import Job

from .builders import TableBuilder
from .exporter import TableExporter


logger = logging.getLogger(__name__)


class ExportJob(Job):
    """
    Background job for exporting Django tables.

    Supports CSV and XLSX exports with configurable table classes,
    filters, table configuration and export options.
    """

    SUPPORTED_FORMATS: ClassVar[tuple[str, ...]] = (
        "csv",
        "xlsx",
    )

    def __init__(
        self,
        *,
        model_class: type[models.Model] | str,
        table_class: type[tables.Table] | str | None = None,
        table_config: dict[str, Any] | None = None,
        filters: dict[str, Any] | None = None,
        table_kwargs: dict[str, Any] | None = None,
        rename_file: bool = True,
        directory: str = "exports",
        export_format: str = "xlsx",
        filename: str | None = None,
        **queueable_kwargs: Any,
    ) -> None:

        super().__init__(**queueable_kwargs)

        self.model_class_path = self._resolve_path(
            model_class,
            models.Model,
            "model",
        )

        self.table_class_path = (
            self._resolve_path(
                table_class,
                tables.Table,
                "table_class",
            )
            if table_class is not None
            else None
        )

        self.export_format = self.normalize_format(export_format)

        self.filters = dict(filters) if filters is not None else {}
        self.table_config = (
            dict(table_config) if table_config is not None else {}
        )
        self.table_kwargs = (
            dict(table_kwargs) if table_kwargs is not None else {}
        )

        self.rename_file = rename_file
        self.directory = directory
        self.filename = filename

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_path(value: type | str, expected_type: type, argument: str) -> str:
        """Validate a class or normalize its import path."""

        if isinstance(value, str):
            if not value.strip():
                raise ValueError(f"{argument} cannot be empty.")

            return value

        if not isinstance(value, type) or not issubclass( value, expected_type):
            raise TypeError(
                f"{argument} must be a valid "
                f"{expected_type.__name__} class or import path."
            )

        if "<locals>" in value.__qualname__:
            raise ValueError(
                f"{argument} must reference an importable class."
            )

        return f"{value.__module__}.{value.__qualname__}"

    @classmethod
    def normalize_format(cls, export_format: str) -> str:
        """Normalize and validate the export format."""

        export_format = export_format.lower().lstrip(".")

        if export_format not in cls.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported export format: {export_format}"
            )

        return export_format

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def handle(self) -> str:
        """Build and export the table."""

        try:
            self.progress(
                current=10,
                total=100,
                message="Initializing export...",
            )

            builder = TableBuilder(
                model=self.model_class_path,
                table_class=self.table_class_path,
                filters=self.filters,
                table_kwargs=self.table_kwargs,
                **self.table_config,
            )

            self.progress(
                current=20,
                total=100,
                message="Generating dataset...",
            )

            table = builder.build()

            exporter = TableExporter(
                table=table,
                export_format=self.export_format,
                rename_file=self.rename_file,
                directory=self.directory,
                filename=self.filename,
            )

            result = exporter.export()

            self.progress(
                current=100,
                total=100,
                message="Export complete.",
            )

            return result

        except Exception:
            logger.exception(
                "Table export failed: execution_id=%s, "
                "model=%s, table=%s, format=%s",
                self.id,
                self.model_class_path,
                self.table_class_path,
                self.export_format,
            )
            raise
