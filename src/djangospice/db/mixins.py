from __future__ import annotations

import json
from typing import Any, Iterable

from django.db import models
from django.core.exceptions import ObjectDoesNotExist

from djangospice.core.serializer import serialize, deserialize
from djangospice.core.serializer import ModelReference


class SerializesModels:
    """
    Adds Djangospice serialization capabilities to Django models.

    This mixin does not override Django's internal pickle state.
    """

    def to_reference(self) -> dict[str, Any]:
        """Return a lightweight reference to this database record."""

        reference = ModelReference.from_model(self)

        return {
            "__type__": "model_reference",
            "app_label": reference.app_label,
            "model_name": reference.model_name,
            "pk": serialize(reference.pk),
        }

    def serialize(self) -> dict[str, Any]:
        """
        Serialize this model using the Djangospice core protocol.

        Models are represented as references by default.
        """
        return self.to_reference()

    def to_dict(
        self,
        include: Iterable[str] | None = None,
        exclude: Iterable[str] | None = None,
        depth: int = 0,
        max_depth: int = 1,
        include_m2m: bool = False,
        use_natural_keys: bool = False,
    ) -> dict[str, Any]:

        if depth > max_depth:
            return {}

        data: dict[str, Any] = {}

        include_set = set(include) if include is not None else None
        exclude_set = set(exclude or [])

        def should_include(name: str) -> bool:
            if name in exclude_set:
                return False

            if include_set is not None and name not in include_set:
                return False

            return True

        # Concrete model fields
        for field in self._meta.concrete_fields:
            name = field.name

            if not should_include(name):
                continue

            if isinstance(field, (models.ForeignKey, models.OneToOneField)):
                raw_value = getattr(self, field.attname)

                if raw_value is None:
                    data[name] = None
                    continue

                if depth < max_depth:
                    try:
                        related = getattr(self, name)
                    except ObjectDoesNotExist:
                        data[name] = None
                        continue

                    if isinstance(related, SerializesModels):
                        data[name] = related.to_dict(
                            depth=depth + 1,
                            max_depth=max_depth,
                        )
                    else:
                        data[name] = serialize(raw_value)
                else:
                    data[name] = serialize(raw_value)

                continue

            value = getattr(self, field.attname)

            if isinstance(field, (models.FileField, models.ImageField)):
                try:
                    value = value.url if value else None
                except ValueError:
                    value = None

            data[name] = serialize(value)

        # Many-to-many fields
        if include_m2m:
            for field in self._meta.many_to_many:
                name = field.name

                if not should_include(name):
                    continue

                cache = getattr(self, "_prefetched_objects_cache", {})

                if name in cache:
                    objects = cache[name]
                    pks = [obj.pk for obj in objects]
                else:
                    pks = list(
                        getattr(self, name).values_list("pk", flat=True)
                    )

                data[name] = serialize(pks)

        if use_natural_keys:
            natural_key = getattr(self, "natural_key", None)

            if callable(natural_key):
                data["natural_key"] = serialize(natural_key())

        return data

    def to_json(self, indent: int | None = None, **kwargs) -> str:
        return json.dumps(
            self.to_dict(**kwargs),
            indent=indent,
            allow_nan=False,
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> models.Model:
        """
        Construct an unsaved model instance.

        Does not create or update database records.
        """
        data = dict(data)

        # Remove non-field metadata.
        data.pop("natural_key", None)

        valid_fields = {
            field.name
            for field in cls._meta.concrete_fields
        }

        valid_attnames = {
            field.attname
            for field in cls._meta.concrete_fields
        }

        kwargs = {
            key: value
            for key, value in data.items()
            if key in valid_fields or key in valid_attnames
        }

        return cls(**kwargs)

    @classmethod
    def from_sdata(cls, value: dict[str, Any]) -> models.Model:
        """
        Reconstruct a model from its serialized reference.

        Resolves an existing database record.
        """

        instance = deserialize(value)

        if not isinstance(instance, cls):
            raise TypeError(
                f"Expected {cls.__name__}, "
                f"got {type(instance).__name__}."
            )

        return instance
