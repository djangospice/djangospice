
from dataclasses import dataclass
from typing import Any, Callable

from django.db.models import Model, QuerySet
from rest_framework.fields import Field


MetadataQuerysetResolver = Callable[
    [Model, Field, str | None, Any],
    QuerySet | None,
]

MetadataURLResolver = Callable[
    [Model, str | None, Any],
    str | None,
]


@dataclass(frozen=True, slots=True)
class MetadataConfig:
    """Configuration for API metadata generation."""

    preload_choices: bool = True
    preload_limit: int = 100

    include_related_model: bool = True
    include_related_url: bool = True

    include_dependencies: bool = True
    include_search_ordering: bool = True
    include_read_only_fields: bool = False

    queryset_resolver: MetadataQuerysetResolver | None = None
    related_url_resolver: MetadataURLResolver | None = None

    def __post_init__(self):
        if self.preload_limit < 0:
            raise ValueError("preload_limit cannot be negative.")
