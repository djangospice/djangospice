from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from django.db import models, transaction
from django.db.models import Model, QuerySet
from django.core.exceptions import ImproperlyConfigured
from rest_framework import serializers

from .relationship import Relationship



class GenericRelatedField(serializers.RelatedField):
    """
    Read-only representation of a generic related object.
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("read_only", True)
        super().__init__(**kwargs)

    def to_representation(self, value):
        if value is None:
            return None

        return {
            "id": value.pk,
            "model_type": value.__class__.__name__,
            "display_name": str(value),
        }
    

class ModelSerializer(serializers.ModelSerializer):
    """
    Base ModelSerializer with action-specific field configuration.

    Supported Meta options:

        fields:
            Standard DRF serializer fields.

        list_fields:
            Fields exposed by list actions.

        detail_fields:
            Fields exposed by retrieve actions.

        create_fields:
            Fields accepted and exposed during creation.

        update_fields:
            Fields accepted and exposed during updates.

        hidden_fields:
            Fields excluded from list responses.

        flatten_fields:
            Related fields represented using their string value
            in list responses.
    """

    class Meta:
        abstract = True
        fields = "__all__"
        list_fields = None
        listing_fields = None
        detail_fields = None
        create_fields = None
        update_fields = None
        hidden_fields = ()
        flatten_fields = ()

    action_field_options = {
        "list": ("list_fields", "listing_fields"),
        "retrieve": ("detail_fields",),
        "create": ("create_fields",),
        "update": ("update_fields",),
        "partial_update": ("update_fields",),
    }

   
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.action = self._get_action()

        self._configure_declared_fields()
        self._configure_action_fields()

    
    def _get_action(self) -> str | None:
        """
        Resolve the current ViewSet action from serializer context.
        """

        view = self.context.get("view")

        return getattr(view, "action", None)


    def _configure_declared_fields(self) -> None:
        """
        Hook for subclasses to configure serializer fields.

        Called before action-specific field selection.
        """
        pass


    def _configure_action_fields(self) -> None:
        """
        Restrict serializer fields according to the current action.
        """

        action = self.action

        if action == "list":
            self._exclude_hidden_fields()

        configured_fields = self._get_action_fields(action)

        if configured_fields is None:
            return

        if configured_fields == "__all__":
            return

        if isinstance(configured_fields, str):
            raise TypeError(
                f"{self.__class__.__name__}.Meta action fields "
                "must be a sequence of field names or '__all__'."
            )

        allowed_fields = set(configured_fields)

        unknown_fields = allowed_fields.difference(self.fields.keys())

        if unknown_fields:
            raise serializers.ImproperlyConfigured(
                f"{self.__class__.__name__} defines unknown "
                f"action fields: {sorted(unknown_fields)}"
            )

        for field_name in list(self.fields):
            if field_name not in allowed_fields:
                self.fields.pop(field_name)

    def _get_action_fields(self, action: str | None):
        """
        Resolve action-specific fields.

        None means use the standard Meta.fields configuration.
        An empty sequence means expose no fields.
        """

        if action not in self.action_field_options:
            return None

        for option in self.action_field_options[action]:
            configured = getattr(self.Meta, option, None)

            if configured is not None:
                return configured

        return None

    def _exclude_hidden_fields(self) -> None:
        """
        Exclude configured hidden fields from list responses.
        """

        hidden_fields = getattr(
            self.Meta,
            "hidden_fields",
            (),
        ) or ()

        for field_name in hidden_fields:
            self.fields.pop(field_name, None)

    def to_representation(self, instance):
        data = super().to_representation(instance)

        if self.action != "list":
            return data

        return self._flatten_fields(instance, data)

    def _flatten_fields(self, instance, data):
        """
        Replace configured related-object representations with
        their string representations in list responses.
        """

        flatten_fields = getattr(
            self.Meta,
            "flatten_fields",
            (),
        ) or ()

        for field_name in flatten_fields:
            if field_name not in data:
                continue

            related_obj = getattr(instance, field_name, None)

            data[field_name] = (
                str(related_obj)
                if related_obj is not None
                else None
            )

        return data


class NestedSerializer(ModelSerializer):
    
    class Meta(ModelSerializer.Meta):
        abstract = True
        relationships = {}

    def _configure_declared_fields(self) -> None:
        super()._configure_declared_fields()

        model = getattr(self.Meta, "model", None)
        if model is None:
            raise ImproperlyConfigured(
                f"{self.__class__.__name__} must define Meta.model."
            )

        relationships = getattr(self.Meta, "relationships", {})

        if not isinstance(relationships, Mapping):
            raise ImproperlyConfigured(
                f"{self.__class__.__name__}.Meta.relationships "
                "must be a mapping."
            )

        self._through_relations = {}

        for name, config in relationships.items():
            self._configure_relationship(model, name, config)

    def _configure_relationship(
        self,
        model: type[Model],
        name: str,
        config: Relationship,
    ) -> None:
        if not isinstance(config, Relationship):
            raise ImproperlyConfigured(
                f"Relationship '{name}' must use Relationship."
            )

        try:
            relation = model._meta.get_field(name)
        except Exception as exc:
            raise ImproperlyConfigured(
                f"'{name}' is not a field on {model.__name__}."
            ) from exc

        supported = (
            models.ForeignKey,
            models.OneToOneField,
            models.ManyToManyField,
        )

        if not isinstance(relation, supported):
            raise ImproperlyConfigured(
                f"Relationship '{name}' must be a ForeignKey, "
                "OneToOneField, or ManyToManyField."
            )

        if name not in self.fields:
            raise ImproperlyConfigured(
                f"Relationship '{name}' must be included in "
                f"{self.__class__.__name__}.Meta.fields."
            )

        related_model = relation.related_model

        self._validate_nested_serializer(
            name,
            config.serializer,
            related_model,
        )

        self._attach_nested_field(name, config, relation)

        if not config.writable:
            return

        if isinstance(relation, models.ManyToManyField):
            self._configure_many_to_many(
                name,
                relation,
                config,
            )
        else:
            self._configure_single_relationship(
                name,
                relation,
                config,
            )

    def _validate_nested_serializer(
        self,
        name: str,
        serializer_class: type[serializers.BaseSerializer],
        related_model: type[Model],
    ) -> None:
        if not isinstance(serializer_class, type) or not issubclass(
            serializer_class,
            serializers.BaseSerializer,
        ):
            raise ImproperlyConfigured(
                f"The serializer configured for '{name}' "
                "must be a DRF serializer class."
            )

        serializer_model = getattr(
            getattr(serializer_class, "Meta", None),
            "model",
            None,
        )

        if serializer_model is not None and serializer_model is not related_model:
            raise ImproperlyConfigured(
                f"The serializer configured for '{name}' must target "
                f"{related_model.__name__}, not {serializer_model.__name__}."
            )

    def _attach_nested_field(
        self,
        name: str,
        config: Relationship,
        relation: models.Field,
    ) -> None:
        self.fields[name] = config.serializer(
            many=relation.many_to_many,
            read_only=True,
        )

    def _configure_single_relationship(
        self,
        name: str,
        relation: models.ForeignKey | models.OneToOneField,
        config: Relationship,
    ) -> None:
        field_name = f"{name}_id"

        self._ensure_field_available(field_name)

        self.fields[field_name] = serializers.PrimaryKeyRelatedField(
            source=name,
            queryset=self.get_related_queryset(
                relation,
                config,
            ),
            allow_null=relation.null,
            required=not relation.null,
        )

    def _configure_many_to_many(
        self,
        name: str,
        relation: models.ManyToManyField,
        config: Relationship,
    ) -> None:
        through_model = relation.remote_field.through

        if through_model._meta.auto_created:
            if config.through_serializer is not None:
                raise ImproperlyConfigured(
                    f"'{name}' uses an automatically created through model. "
                    "A through_serializer is only supported for custom "
                    "through models."
                )

            field_name = f"{name}_ids"
            self._ensure_field_available(field_name)

            self.fields[field_name] = serializers.PrimaryKeyRelatedField(
                source=name,
                many=True,
                queryset=self.get_related_queryset(
                    relation,
                    config,
                ),
            )
            return

        if config.through_serializer is None:
            raise ImproperlyConfigured(
                f"'{name}' uses a custom through model. Provide a "
                "through_serializer or set writable=False."
            )

        self._configure_through_relationship(
            name,
            relation,
            config.through_serializer,
        )

    def _configure_through_relationship(
        self,
        name: str,
        relation: models.ManyToManyField,
        serializer_class: type[serializers.BaseSerializer],
    ) -> None:
        through_model = relation.remote_field.through

        if not isinstance(serializer_class, type) or not issubclass(
            serializer_class,
            serializers.BaseSerializer,
        ):
            raise ImproperlyConfigured(
                f"The through_serializer for '{name}' must be a "
                "DRF serializer class."
            )

        serializer_model = getattr(
            getattr(serializer_class, "Meta", None),
            "model",
            None,
        )

        if serializer_model is not through_model:
            raise ImproperlyConfigured(
                f"The through_serializer for '{name}' must target "
                f"{through_model.__name__}."
            )

        source_field = relation.m2m_field_name()
        target_field = relation.m2m_reverse_field_name()

        serializer_meta = getattr(serializer_class, "Meta", None)
        serializer_fields = getattr(serializer_meta, "fields", None)

        if (
            not isinstance(serializer_fields, (list, tuple))
            or source_field in serializer_fields
            or target_field not in serializer_fields
        ):
            raise ImproperlyConfigured(
                f"The through_serializer for '{name}' must explicitly "
                f"include '{target_field}' and exclude '{source_field}'."
            )

        field_name = f"{name}_through"
        self._ensure_field_available(field_name)

        self.fields[field_name] = serializer_class(
            many=True,
            write_only=True,
        )

        self._through_relations[field_name] = {
            "model": through_model,
            "source_field": source_field,
        }

    def _ensure_field_available(self, name: str) -> None:
        if name in self.fields:
            raise ImproperlyConfigured(
                f"Cannot generate relationship field '{name}' because "
                "a field with that name already exists."
            )

    def get_related_queryset(
        self,
        relation: models.Field,
        config: Relationship,
    ) -> QuerySet:
        related_model = relation.related_model
        queryset = config.queryset

        if callable(queryset):
            queryset = queryset(self, relation, related_model)

        if queryset is None:
            queryset = related_model._default_manager.all()

        if not isinstance(queryset, QuerySet):
            raise ImproperlyConfigured(
                f"The queryset for relationship '{relation.name}' "
                "must resolve to a Django QuerySet."
            )

        if queryset.model is not related_model:
            raise ImproperlyConfigured(
                f"The queryset for relationship '{relation.name}' "
                f"must target {related_model.__name__}."
            )

        return queryset

    def create(self, validated_data: dict[str, Any]) -> Model:
        through_data = self._extract_through_data(validated_data)

        with transaction.atomic():
            instance = super().create(validated_data)
            self._save_through_data(instance, through_data)

        return instance

    def update(
        self,
        instance: Model,
        validated_data: dict[str, Any],
    ) -> Model:
        through_data = self._extract_through_data(validated_data)

        with transaction.atomic():
            instance = super().update(instance, validated_data)
            self._save_through_data(instance, through_data)

        return instance

    def _extract_through_data(
        self,
        validated_data: dict[str, Any],
    ) -> dict[str, list[dict[str, Any]]]:
        return {
            field_name: validated_data.pop(field_name)
            for field_name in self._through_relations
            if field_name in validated_data
        }

    def _save_through_data(
        self,
        instance: Model,
        through_data: dict[str, list[dict[str, Any]]],
    ) -> None:
        for field_name, records in through_data.items():
            config = self._through_relations[field_name]
            through_model = config["model"]
            source_field = config["source_field"]

            manager = through_model._default_manager

            manager.filter(**{source_field: instance}).delete()

            for record in records:
                if source_field in record:
                    raise ImproperlyConfigured(
                        f"The through serializer for '{field_name}' "
                        f"must not provide '{source_field}'."
                    )

                manager.create(
                    **record,
                    **{source_field: instance},
                )


class OptionSerializer(ModelSerializer):
    class Meta(ModelSerializer.Meta):
        fields = ["id", "name", "value", "slug", "code", "description", "is_visible"]
        abstract = True

