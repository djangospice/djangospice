
from django_filters.rest_framework import DjangoFilterBackend

from .helper import MetadataHelper
from .resolver import ModelResolver


class FilterInspector:
    """Inspect a view's configured Django FilterSet."""

    def __init__(self, view, config):
        self.view = view
        self.config = config
        self.queryset = view.get_queryset()
        self.model = self.queryset.model

    def get_filterset_class(self):
        filterset_class = getattr(
            self.view,
            "filterset_class",
            None,
        )

        if filterset_class is not None:
            return filterset_class

        for backend in getattr(
            self.view,
            "filter_backends",
            [],
        ):
            if not isinstance(backend, type):
                continue

            if not issubclass(backend, DjangoFilterBackend):
                continue

            return backend().get_filterset_class(
                self.view,
                self.queryset,
            )

        return None

    def describe_filters(self):
        filterset_class = self.get_filterset_class()

        if filterset_class is None:
            return {}

        result = {}

        for name, filter_field in filterset_class.base_filters.items():
            field_path = filter_field.field_name or name

            related_model, last_field = ModelResolver.resolve_field(
                self.model,
                field_path,
            )

            data = {
                "label": (
                    filter_field.label
                    or name.replace("_", " ").title()
                ),
                "type": MetadataHelper.detect_type(
                    filter_field,
                    related_model,
                    last_field,
                ),
            }

            MetadataHelper.attach_relationship_info(
                data,
                filter_field,
                related_model=related_model,
                path=field_path,
                view=self.view,
                config=self.config,
            )

            if data["type"] == "choice":
                MetadataHelper.attach_choice_info(
                    data,
                    filter_field,
                )

            if self.config.include_dependencies:
                MetadataHelper.attach_dependencies(
                    data,
                    ModelResolver.get_depends_on(field_path),
                    ModelResolver.get_depends_chain(field_path),
                )

            result[name] = data

        return result
