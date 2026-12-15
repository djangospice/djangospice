
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rest_framework.permissions import BasePermission


class PermissionResolver:
    """
    Shared utilities for resolving Django model and object permissions.

    Permission values can be expressed as operations:

        "view"
        "add"
        "change"
        "delete"

    Or as explicit Django permission names:

        "students.view_student"
        "students.approve_student"

    A value of None or an empty collection means no permission
    is required for the configured action.
    """

    @staticmethod
    def get_operations(
        request,
        view,
        standard_actions: set[str],
        perms_map: dict[str, tuple[str, ...]],
        action_attribute: str,
    ) -> str | Iterable[str] | None:
        action = getattr(view, "action", None)

        if action and action not in standard_actions:
            action_permissions = getattr(
                view,
                action_attribute,
                {},
            ) or {}

            return action_permissions.get(action, "change")

        return perms_map.get(request.method.upper())

    @staticmethod
    def has_operations(
        operations: str | Iterable[str] | None,
    ) -> bool:
        if operations is None:
            return False

        if isinstance(operations, str):
            return bool(operations.strip())

        return any(bool(operation) for operation in operations)

    @staticmethod
    def build_permissions(
        operations: str | Iterable[str] | None,
        model_meta,
    ) -> list[str]:
        if operations is None:
            return []

        if isinstance(operations, str):
            operations = (operations,)

        permissions = []

        for operation in operations:
            if not operation:
                continue

            operation = operation.strip()

            if not operation:
                continue

            # Explicit Django permission: app_label.codename
            if "." in operation:
                permissions.append(operation)
            else:
                # Model permission operation: view, add, change, delete
                permissions.append(
                    f"{model_meta.app_label}.{operation}_{model_meta.model_name}"
                )

        return permissions

    @staticmethod
    def get_model(view) -> Any | None:
        """
        Resolve the model from a ViewSet queryset.

        Supports class-level querysets and dynamically implemented
        get_queryset() methods.
        """

        queryset = getattr(view, "queryset", None)

        if queryset is None:
            get_queryset = getattr(view, "get_queryset", None)

            if not callable(get_queryset):
                return None

            queryset = get_queryset()

        return getattr(queryset, "model", None)


class ModelPermission(BasePermission):
    """
    Enforce Django model-level permissions on API ViewSets.

    Standard HTTP methods:

        GET     -> view
        POST    -> add
        PUT     -> change
        PATCH   -> change
        DELETE  -> delete

    Custom ViewSet actions require change permission by default.

    Override this behavior through the ViewSet's action_permissions
    mapping.

    OPTIONS and HEAD do not require model permissions.

    Multiple configured permissions must all be satisfied.
    """

    perms_map = {
        "GET": ("view",),
        "POST": ("add",),
        "PUT": ("change",),
        "PATCH": ("change",),
        "DELETE": ("delete",),
        "OPTIONS": (),
        "HEAD": (),
    }

    standard_actions = {
        "list",
        "retrieve",
        "create",
        "update",
        "partial_update",
        "destroy",
    }

    def has_permission(self, request, view) -> bool:
        user = request.user

        operations = PermissionResolver.get_operations(
            request,
            view,
            self.standard_actions,
            self.perms_map,
            "action_permissions",
        )

        # Unknown methods are denied.
        if operations is None:
            return False

        # OPTIONS, HEAD, and explicitly unprotected actions.
        if not PermissionResolver.has_operations(operations):
            return True

        if not user or not user.is_authenticated:
            return False

        if user.is_superuser:
            return True

        model = PermissionResolver.get_model(view)

        if model is None:
            return False

        permissions = PermissionResolver.build_permissions(
            operations,
            model._meta,
        )

        return bool(permissions) and all(
            user.has_perm(permission)
            for permission in permissions
        )

    def has_object_permission(self, request, view, obj) -> bool:
        """
        ModelPermission does not perform object-level authorization.

        Use ObjectPermission or another DRF permission class for
        object-specific access control.
        """

        return True


class ObjectPermission(BasePermission):
    """
    Enforce Django object-level permissions on API ViewSets.

    Standard HTTP methods:

        GET     -> view
        POST    -> add
        PUT     -> change
        PATCH   -> change
        DELETE  -> delete

    Custom detail actions require change permission by default.

    Override this behavior through the ViewSet's
    object_action_permissions mapping.

    Object permissions are evaluated only when DRF checks a
    specific object.

    Multiple configured permissions must all be satisfied.
    """

    perms_map = {
        "GET": ("view",),
        "POST": ("add",),
        "PUT": ("change",),
        "PATCH": ("change",),
        "DELETE": ("delete",),
        "OPTIONS": (),
        "HEAD": (),
    }

    standard_actions = {
        "list",
        "retrieve",
        "create",
        "update",
        "partial_update",
        "destroy",
    }

    def has_permission(self, request, view) -> bool:
        """
        Defer object-specific authorization to has_object_permission().

        Model-level permissions should be enforced separately through
        ModelPermission.
        """

        return True

    def has_object_permission(self, request, view, obj) -> bool:
        user = request.user

        if not user or not user.is_authenticated:
            return False

        if user.is_superuser:
            return True

        model_meta = getattr(obj, "_meta", None)

        if model_meta is None:
            return False

        operations = PermissionResolver.get_operations(
            request,
            view,
            self.standard_actions,
            self.perms_map,
            "object_action_permissions",
        )

        # Unknown methods are denied.
        if operations is None:
            return False

        # Explicitly unprotected object actions.
        if not PermissionResolver.has_operations(operations):
            return True

        permissions = PermissionResolver.build_permissions(
            operations,
            model_meta,
        )

        return bool(permissions) and all(
            user.has_perm(permission, obj)
            for permission in permissions
        )
