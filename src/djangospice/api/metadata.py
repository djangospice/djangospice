
from rest_framework.metadata import SimpleMetadata

from .meta.config import MetadataConfig
from .meta.helper import MetadataHelper
from .meta.inspector import FilterInspector


class Metadata(SimpleMetadata):
    """Djangospice metadata provider."""

    config = MetadataConfig()

    def get_config(self, view):
        return getattr(view, "metadata_config", None) or self.config

    def get_field_info(self, field, view=None, config=None):
        field_info = super().get_field_info(field)

        field_info["name"] = getattr(field, "field_name", "")
        field_info["type"] = MetadataHelper.detect_type(field)

        MetadataHelper.attach_relationship_info(
            field_info,
            field,
            view=view,
            config=config or self.config,
        )

        if field_info["type"] == "choice":
            MetadataHelper.attach_choice_info(
                field_info,
                field,
            )

        if not field_info.get("label"):
            source = getattr(field, "source", None)
            name = source or getattr(field, "field_name", "")

            if name and name != "*":
                clean_name = name.split(".")[-1]

                if clean_name.endswith("_id"):
                    clean_name = clean_name[:-3]

                field_info["label"] = clean_name.replace(
                    "_",
                    " ",
                ).title()

        if getattr(field, "max_length", None) is not None:
            field_info["max_length"] = field.max_length

        if getattr(field, "max_digits", None) is not None:
            field_info["max_digits"] = field.max_digits
            field_info["decimal_places"] = field.decimal_places

        return field_info

    def determine_metadata(self, request, view):
        metadata = super().determine_metadata(request, view)
        config = self.get_config(view)

        get_serializer = getattr(view, "get_serializer", None)

        if callable(get_serializer):
            serializer = get_serializer()

            if serializer is not None:
                metadata["fields"] = {
                    name: self.get_field_info(
                        field,
                        view=view,
                        config=config,
                    )
                    for name, field in serializer.fields.items()
                    if config.include_read_only_fields
                    or not field.read_only
                }

        metadata["filter_fields"] = FilterInspector(
            view,
            config,
        ).describe_filters()

        if config.include_search_ordering:
            metadata["search_fields"] = list(
                getattr(view, "search_fields", []) or []
            )

            metadata["ordering_fields"] = list(
                getattr(view, "ordering_fields", []) or []
            )

        return metadata
