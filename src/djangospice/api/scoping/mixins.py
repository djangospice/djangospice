
from __future__ import annotations

from collections.abc import Mapping

from django.db.models import QuerySet

from .registry import ScopeDefinition, ScopeRegistry


class ScopedQuerySetMixin:
    """
    Apply inherited, default, and action-specific queryset scopes.

    Scope configuration is inherited across the ViewSet class hierarchy.
    Child classes can extend, replace, or exclude inherited scopes.
    """

    queryset_scopes: tuple[ScopeDefinition, ...] = ()

    action_queryset_scopes: Mapping[
        str,
        tuple[ScopeDefinition, ...],
    ] = {}

    exclude_queryset_scopes: tuple[ScopeDefinition, ...] = ()

    exclude_action_queryset_scopes: Mapping[
        str,
        tuple[ScopeDefinition, ...],
    ] = {}

    replace_queryset_scopes = False

    replace_action_queryset_scopes = False

    def get_queryset(self) -> QuerySet:
        queryset = super().get_queryset()

        return ScopeRegistry.apply(
            queryset=queryset,
            scopes=self.get_queryset_scopes(),
            request=self.request,
            view=self,
        )

    def get_queryset_scopes(self) -> tuple[ScopeDefinition, ...]:
        return (
            *self.get_default_queryset_scopes(),
            *self.get_action_queryset_scopes(),
        )

    def get_default_queryset_scopes(self) -> tuple[ScopeDefinition, ...]:
        scopes = self._resolve_inherited_scopes(
            attribute="queryset_scopes",
            replacement="replace_queryset_scopes",
        )

        excluded = self._resolve_inherited_scopes(
            attribute="exclude_queryset_scopes",
        )

        return self._exclude_scopes(scopes, excluded)

    def get_action_queryset_scopes(self) -> tuple[ScopeDefinition, ...]:
        action = getattr(self, "action", None)

        if not action:
            return ()

        scopes = self._resolve_action_scopes(
            action,
            replacement="replace_action_queryset_scopes",
        )

        excluded = self._resolve_action_scopes(
            action,
            exclusion=True,
        )

        return self._exclude_scopes(scopes, excluded)

    def _resolve_inherited_scopes(
        self,
        attribute: str,
        replacement: str | None = None,
    ) -> tuple[ScopeDefinition, ...]:
        scopes = []

        for base in reversed(type(self).__mro__):
            configured = base.__dict__.get(attribute, ())

            if replacement and base.__dict__.get(replacement, False):
                scopes.clear()

            scopes.extend(configured or ())

        return self._unique(scopes)

    def _resolve_action_scopes(
        self,
        action: str,
        replacement: str | None = None,
        exclusion: bool = False,
    ) -> tuple[ScopeDefinition, ...]:
        scopes = []

        attribute = (
            "exclude_action_queryset_scopes"
            if exclusion
            else "action_queryset_scopes"
        )

        for base in reversed(type(self).__mro__):
            configured = base.__dict__.get(attribute, {}) or {}

            if replacement and base.__dict__.get(replacement, False):
                scopes.clear()

            scopes.extend(configured.get(action, ()))

        return self._unique(scopes)

    @classmethod
    def _unique(cls, scopes):
        """
        Remove duplicate scope definitions while preserving order.
        """

        result = []
        identities = set()

        for scope in scopes:
            identity = cls._scope_identity(scope)

            if identity in identities:
                continue

            identities.add(identity)
            result.append(scope)

        return tuple(result)

    @staticmethod
    def _scope_identity(scope):
        """
        Generate a stable identity for a scope definition.
        """

        from .scope import ScopeConfig

        if isinstance(scope, ScopeConfig):
            return (
                scope.scope,
                cls_frozen(scope.options),
            )

        return scope

    @staticmethod
    def _exclude_scopes(scopes, excluded):
        excluded_ids = {
            ScopedQuerySetMixin._scope_identity(scope)
            for scope in excluded
        }

        return tuple(
            scope
            for scope in scopes
            if ScopedQuerySetMixin._scope_identity(scope)
            not in excluded_ids
        )


def cls_frozen(value):
    """
    Convert configuration values into hashable representations.
    """

    if isinstance(value, Mapping):
        return tuple(
            sorted(
                (key, cls_frozen(item))
                for key, item in value.items()
            )
        )

    if isinstance(value, (list, tuple)):
        return tuple(cls_frozen(item) for item in value)

    if isinstance(value, set):
        return frozenset(cls_frozen(item) for item in value)

    try:
        hash(value)
    except TypeError:
        return repr(value)

    return value
