from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .scope import QuerySetScope


@dataclass(frozen=True, slots=True)
class ScopeConfig:
    """
    Configure a queryset scope with constructor options.

    Example:

        ScopeConfig(
            scope=FieldValueScope,
            options={"field": "status", "value": "published"},
        )
    """

    scope: type[QuerySetScope]
    options: Mapping[str, Any] = field(default_factory=dict)