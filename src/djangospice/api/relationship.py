from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.db.models import Model, QuerySet
from rest_framework.serializers import BaseSerializer


RelatedQuerySet = (
    QuerySet
    | Callable[[Any, Any, type[Model]], QuerySet]
)


@dataclass(frozen=True, slots=True)
class Relationship:
    """
    Defines how a model relationship is represented and written.

    Attributes:
        serializer:
            Serializer used to represent the related object.

        queryset:
            Optional queryset or callable used to resolve writable
            related-object references.

        through_serializer:
            Serializer used to validate writes to a custom many-to-many
            through model.

        writable:
            Whether the relationship accepts input during deserialization.
    """

    serializer: type[BaseSerializer]
    queryset: RelatedQuerySet | None = None
    through_serializer: type[BaseSerializer] | None = None
    writable: bool = True