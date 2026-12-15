
from collections.abc import Mapping

from django.db import DatabaseError, models
from django_filters import filters as df_filters
from rest_framework import serializers


class MetadataHelper:
    """Shared utilities for describing API fields."""

    @classmethod
    def detect_type(cls, obj, related_model=None, last_field=None):
        if isinstance(
            last_field,
            (
                models.ForeignKey,
                models.OneToOneField,
                models.ManyToOneRel,
                models.OneToOneRel,
            ),
        ):
            return "foreignkey"

        if isinstance(
            last_field,
            (
                models.ManyToManyField,
                models.ManyToManyRel,
            ),
        ):
            return "manytomany"

        if isinstance(
            obj,
            (
                df_filters.ModelMultipleChoiceFilter,
                serializers.ManyRelatedField,
            ),
        ):
            return "manytomany"

        if isinstance(
            obj,
            (
                df_filters.ModelChoiceFilter,
                serializers.PrimaryKeyRelatedField,
            ),
        ):
            return "foreignkey"

        if isinstance(
            obj,
            (
                df_filters.ChoiceFilter,
                serializers.ChoiceField,
            ),
        ):
            return "choice"

        if isinstance(
            obj,
            (
                df_filters.NumberFilter,
                df_filters.RangeFilter,
                serializers.IntegerField,
                serializers.FloatField,
                serializers.DecimalField,
            ),
        ):
            return "number"

        if isinstance(
            obj,
            (
                df_filters.BooleanFilter,
                serializers.BooleanField,
            ),
        ):
            return "boolean"

        if isinstance(
            obj,
            (df_filters.DateFilter, serializers.DateField),
        ):
            return "date"

        if isinstance(
            obj,
            (df_filters.DateTimeFilter, serializers.DateTimeField),
        ):
            return "datetime"

        if isinstance(obj, serializers.TimeField):
            return "time"

        if isinstance(obj, serializers.EmailField):
            return "email"

        if isinstance(obj, serializers.URLField):
            return "url"

        if isinstance(obj, serializers.FileField):
            return "file"

        if isinstance(last_field, models.BooleanField):
            return "boolean"

        if isinstance(last_field, models.DateTimeField):
            return "datetime"

        if isinstance(last_field, models.DateField):
            return "date"

        if isinstance(last_field, models.TimeField):
            return "time"

        if isinstance(
            last_field,
            (
                models.IntegerField,
                models.FloatField,
                models.DecimalField,
            ),
        ):
            return "number"

        if getattr(last_field, "choices", None):
            return "choice"

        return "string"

    @classmethod
    def format_choices(cls, choices):
        """Normalize flat and grouped choices."""

        if not choices:
            return []

        if isinstance(choices, Mapping):
            choices = choices.items()

        formatted = []

        def flatten(items):
            for item in items:
                if not isinstance(item, (list, tuple)) or len(item) != 2:
                    continue

                value, label = item

                if isinstance(label, (list, tuple, Mapping)):
                    flatten(
                        label.items()
                        if isinstance(label, Mapping)
                        else label
                    )
                else:
                    formatted.append({
                        "value": value,
                        "label": str(label),
                    })

        flatten(choices)
        return formatted

    @classmethod
    def get_related_queryset(
        cls,
        obj,
        model,
        path,
        view,
        config,
    ):
        """Resolve the queryset used for related choice preloading."""

        if config.queryset_resolver:
            return config.queryset_resolver(
                model,
                obj,
                path,
                view,
            )

        queryset = getattr(obj, "queryset", None)

        if queryset is not None:
            return queryset

        return None

    @classmethod
    def attach_relationship_info(
        cls,
        data,
        obj,
        related_model=None,
        path=None,
        view=None,
        config=None,
    ):
        if data["type"] not in ("foreignkey", "manytomany"):
            return

        model = related_model or getattr(
            getattr(obj, "queryset", None),
            "model",
            None,
        )

        if model is None:
            return

        if config.include_related_model:
            data["model"] = model._meta.label

        if config.include_related_url and config.related_url_resolver:
            url = config.related_url_resolver(
                model,
                path,
                view,
            )

            if url:
                data["related_url"] = url

        if not config.preload_choices:
            return

        try:
            queryset = cls.get_related_queryset(
                obj,
                model,
                path,
                view,
                config,
            )

            if queryset is None:
                data["use_choices"] = False
                return

            if queryset.model is not model:
                data["use_choices"] = False
                return

            items = list(
                queryset[: config.preload_limit + 1]
            )

            if len(items) > config.preload_limit:
                data["use_choices"] = False
                return

            data["use_choices"] = True
            data["choices"] = [
                {
                    "value": str(item.pk),
                    "label": str(item),
                }
                for item in items
            ]

        except DatabaseError:
            data["use_choices"] = False

    @classmethod
    def attach_choice_info(cls, data, obj):
        choices = getattr(obj, "choices", None)

        if choices is None:
            extra = getattr(obj, "extra", {})

            if isinstance(extra, Mapping):
                choices = extra.get("choices")

        formatted = cls.format_choices(choices)

        if formatted:
            data["choices"] = formatted

    @classmethod
    def attach_dependencies(cls, data, depends_on, depends_chain):
        if depends_on:
            data["depends_on"] = depends_on

        if depends_chain:
            data["depends_chain"] = depends_chain
            data["filter_param"] = depends_chain[-1]

        elif depends_on:
            data["filter_param"] = depends_on
