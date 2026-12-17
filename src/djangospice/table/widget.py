
from __future__ import annotations

from string import ascii_uppercase
from typing import Any, ClassVar

import django_filters
import django_tables2 as tables

from djangospice.exec.action import Actions
from djangospice.exec.decorators import get
from djangospice.utils import get_template_name
from djangospice.widget.widget import Widget

from .builders import TableExportConfig, TableExportFilter
from .composers import TableComposer, FilterComposer, SearchComposer
from .fields import TableField
from .jobs import ExportJob
from .skeleton import TableSkeleton
from .apps import namespace


class TableWidget(Widget):
    """A configurable, server-rendered django-tables2 widget."""

    template_name = get_template_name("table.html", namespace)

    # ------------------------------------------------------------------
    # TABLE
    # ------------------------------------------------------------------

    table_class: ClassVar[type[tables.Table] | None] = None
    fields: ClassVar[tuple[TableField | str, ...] | str | None] = None
    exclude: ClassVar[tuple[str, ...] | str | None] = None

    # ------------------------------------------------------------------
    # SEARCH
    # ------------------------------------------------------------------

    searchable = True
    search_fields: ClassVar[tuple[str, ...]] = ()
    search_parameter = "q"

    # ------------------------------------------------------------------
    # FILTERING
    # ------------------------------------------------------------------

    filterable = True
    filter_class: ClassVar[type[django_filters.FilterSet] | None] = None
    filter_fields: ClassVar[tuple[str, ...] | dict[str, list[str]] | None] = None

    # ------------------------------------------------------------------
    # ALPHABET FILTER
    # ------------------------------------------------------------------

    show_alphabet = True
    alphabet: ClassVar[tuple[str, ...]] = tuple(ascii_uppercase)
    alphabet_parameter = "letter"
    alphabet_field = "name"

    # ------------------------------------------------------------------
    # PAGINATION
    # ------------------------------------------------------------------

    paginate = True
    sortable = True
    page_size = 20
    page_parameter = "page"
    page_size_parameter = "page_size"
    page_size_options: ClassVar[tuple[int, ...]] = (10, 20, 50, 100)
    max_page_size = 100

    # ------------------------------------------------------------------
    # SELECTION
    # ------------------------------------------------------------------

    selectable = True
    object_parameter = "id"
    objects_parameter = "ids"

    # ------------------------------------------------------------------
    # DISPLAY
    # ------------------------------------------------------------------

    show_header = True
    show_footer = True
    empty_message = "No records found."

    row_url = None
    row_target = "_self"

    # ------------------------------------------------------------------
    # EXPORT
    # ------------------------------------------------------------------

    exportable = True

    export_formats: ClassVar[tuple[str, ...]] = (
        "csv",
        "xlsx",
    )

    export_directory = "exports"
    export_unique_filename = True

    # ------------------------------------------------------------------
    # LIFECYCLE
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        super().initialize()

        self.table: tables.Table | None = None
        self.filterset = None

        self.search = SearchComposer(
            request=self.request,
            fields=self.search_fields,
            parameter=self.search_parameter,
        )

        self.filters = FilterComposer(
            request=self.request,
            model=self.model,
            filter_class=self.filter_class,
            filter_fields=self.filter_fields,
        )

        self.table_composer = TableComposer(
            request=self.request,
            model=self.model,
            table_class=self.table_class,
            fields=self.fields,
            exclude=self.exclude,
            paginate=self.paginate,
            page_size=self.page_size,
            page_parameter=self.page_parameter,
            page_size_parameter=self.page_size_parameter,
            page_size_options=self.page_size_options,
            max_page_size=self.max_page_size,
        )

        self.page_size_options = tuple(
            sorted(set(self.page_size_options) | {self.page_size})
        )

    def configure(self) -> None:
        super().configure()
        self.table = self.build_table()

    # ------------------------------------------------------------------
    # ACTIONS
    # ------------------------------------------------------------------

    @property
    def row_actions(self) -> Actions:
        return self.get_actions_by_group("row")

    @property
    def bulk_actions(self) -> Actions:
        return self.get_actions_by_group("bulk")

    # ------------------------------------------------------------------
    # SELECTION
    # ------------------------------------------------------------------

    def get_selected_rows(self):
        if not self.request:
            return []

        return self.get_list(self.objects_parameter)

    def get_selected_row(self):
        if not self.request:
            return None

        return self.get_value(self.object_parameter)

    # ------------------------------------------------------------------
    # DISPLAY
    # ------------------------------------------------------------------

    def get_row_url(self):
        return self.row_url

    def get_row_target(self):
        return self.row_target

    def get_skeleton(self):
        return TableSkeleton(rows=10)

    # ------------------------------------------------------------------
    # QUERYSET
    # ------------------------------------------------------------------

    def get_queryset(self):
        """
        Build the queryset using the current request state.

        Filtering order:
        1. Base queryset
        2. FilterSet
        3. Search
        4. Alphabet filter
        """
        queryset = super().get_queryset()

        queryset = self.filters.apply(queryset)
        self.filterset = self.filters.filterset

        if self.searchable:
            queryset = self.search.apply(queryset)

        return self.apply_alphabet_filter(queryset)

    def apply_alphabet_filter(self, queryset):
        if not self.show_alphabet or not self.alphabet_field:
            return queryset

        letter = self.get_current_letter()

        if letter not in self.alphabet:
            return queryset

        return queryset.filter(
            **{
                f"{self.alphabet_field}__istartswith": letter,
            }
        )

    def get_current_letter(self) -> str | None:
        letter = self.query_state.get(self.alphabet_parameter)

        return str(letter).upper() if letter else None

    # ------------------------------------------------------------------
    # TABLE
    # ------------------------------------------------------------------

    def build_table(self) -> tables.Table:
        table = self.table_composer.compose(self.get_queryset())

        # Used by RowActionsColumn to resolve row-specific actions.
        table.widget = self

        return table

    # ------------------------------------------------------------------
    # PAGINATION
    # ------------------------------------------------------------------

    def get_page_size(self) -> int:
        return self.table_composer.pagination.get_page_size()

    def get_page_size_options(self) -> tuple[int, ...]:
        return tuple(
            size
            for size in self.page_size_options
            if 0 < size <= self.max_page_size
        )

    # ------------------------------------------------------------------
    # CONTEXT
    # ------------------------------------------------------------------

    def get_context_data(self) -> dict[str, Any]:
        context = super().get_context_data()

        context.update(
            {
                "title": getattr(self, "title", ""),
                "description": getattr(self, "description", ""),

                # Table
                "table": self.table,
                "table_id": self.id,
                "table_url": self.base_url,
                "table_target": self.get_widget_target(),
                "empty_message": self.empty_message,

                # Search
                "searchable": self.searchable,
                "sortable": self.sortable,
                "search_parameter": self.search_parameter,
                "search_term": self.query_state.get(
                    self.search_parameter
                ),

                # Filters
                "filterable": self.filterable,
                "filterset": self.filterset,

                # Alphabet
                "show_alphabet": self.show_alphabet,
                "alphabet": self.alphabet,
                "alphabet_parameter": self.alphabet_parameter,
                "current_letter": self.get_current_letter(),

                # Pagination
                "page_size": self.get_page_size(),
                "page_parameter": self.page_parameter,
                "page_size_options": self.get_page_size_options(),
                "page_size_parameter": self.page_size_parameter,

                # Actions
                "bulk_actions": self.bulk_actions,
                "row_actions": self.row_actions,

                # Selection
                "selectable": self.selectable,
                "object_parameter": self.object_parameter,
                "objects_parameter": self.objects_parameter,

                # Display
                "show_header": self.show_header,
                "show_footer": self.show_footer,

                "row_url": self.get_row_url(),
                "row_target": self.get_row_target(),

                # Export
                "exportable": self.exportable,
                "export_formats": self.export_formats,
            }
        )

        return context

    # ------------------------------------------------------------------
    # EXPORT
    # ------------------------------------------------------------------
    def get_export_filters(self) -> dict:
        return TableExportFilter(
            filterset=self.filterset if self.filterable else None,
            query_state=self.query_state,
            search_fields=(
                self.search_fields
                if self.searchable
                else None
            ),
            search_parameter=(
                self.search_parameter
                if self.searchable
                else None
            ),
            alphabet=(
                self.alphabet
                if self.show_alphabet
                else None
            ),
            alphabet_field=(
                self.alphabet_field
                if self.show_alphabet
                else None
            ),
            alphabet_parameter=(
                self.alphabet_parameter
                if self.show_alphabet
                else None
            ),
        ).build()


    def get_export_config(self) -> dict:
        return TableExportConfig(
            resolver=self.table_composer.resolver,
        ).build()

    def export_data(self, export_format: str):

        if not self.exportable:
            return self.response().error("Export is disabled.")

        export_format = export_format.lower().lstrip(".")

        if export_format not in self.export_formats:
            return self.response().error(
                f"Unsupported export format: {export_format}"
            )

        config = self.get_export_config()

        job = ExportJob(
            model_class=config["model_class"],
            table_class=config["table_class"],
            table_config=config["table_config"],
            export_format=export_format,
            filters=self.get_export_filters(),
            directory=self.export_directory,
            rename_file=self.export_unique_filename,
        )

        job.dispatch()

        return self.response().info("Export started.")
             

    @get
    def export_excel(self):
        return self.export_data("xlsx")

    @get
    def export_csv(self):
        return self.export_data("csv")
