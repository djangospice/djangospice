
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from django.db.models import QuerySet

from .config import  ScopeConfig
from .scope import QuerySetScope


ScopeDefinition = type[QuerySetScope] | ScopeConfig


class ScopeRegistry:
    """
    Resolve and apply queryset scopes.

    Scopes are applied sequentially in their configured order.
    """

    @classmethod
    def apply(
        cls,
        queryset: QuerySet,
        scopes: Iterable[ScopeDefinition],
        request: Any,
        view: Any,
    ) -> QuerySet:
        if not isinstance(queryset, QuerySet):
            raise TypeError(
                "QuerySet scopes require a Django QuerySet."
            )

        original_model = queryset.model

        for definition in scopes:
            scope = cls.resolve(definition)

            queryset = scope.apply(
                queryset,
                request,
                view,
            )

            if not isinstance(queryset, QuerySet):
                raise TypeError(
                    f"{scope.__class__.__name__}.apply() "
                    "must return a Django QuerySet."
                )

            if queryset.model is not original_model:
                raise TypeError(
                    f"{scope.__class__.__name__}.apply() "
                    "must preserve the original queryset model."
                )

        return queryset

    @staticmethod
    def resolve(
        definition: ScopeDefinition,
    ) -> QuerySetScope:
        """
        Instantiate a scope definition.
        """

        if isinstance(definition, ScopeConfig):
            scope_class = definition.scope
            options = definition.options

        else:
            scope_class = definition
            options = {}

        if (
            not isinstance(scope_class, type)
            or not issubclass(scope_class, QuerySetScope)
        ):
            raise TypeError(
                "Configured scopes must be QuerySetScope subclasses."
            )

        if not isinstance(options, dict) and not hasattr(
            options, "keys"
        ):
            raise TypeError(
                "Scope options must be a mapping."
            )

        return scope_class(**options)
