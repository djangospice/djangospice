
from __future__ import annotations

from django.contrib.auth.models import Permission
from django.db.models import (
    CharField,
    Exists,
    F,
    OuterRef,
    Q,
    QuerySet,
    Value,
)
from django.db.models.functions import Concat

from .models import AppStatus, AppInstance
from .exceptions import AppNotRegistered


class AppAccess:
    """Resolve application access using Django's native permissions."""

    CONTENT_TYPE_MODEL = "djangospice_app"

    def __init__(self, user) -> None:
        self.user = user

    @property
    def is_authenticated(self) -> bool:
        return bool(
            self.user
            and self.user.is_authenticated
        )

    @property
    def is_superuser(self) -> bool:
        return bool(
            self.is_authenticated
            and self.user.is_superuser
        )

    # ------------------------------------------------------------------
    # Application access
    # ------------------------------------------------------------------

    def apps(self) -> QuerySet[AppInstance]:
        """Return enabled applications the user can manage."""

        queryset = AppInstance.objects.filter(
            status=AppStatus.INSTALLED,
            enabled=True,
        )

        if not self.is_authenticated:
            return queryset.none()

        if self.is_superuser:
            return queryset

        # Find applications for which the user has the management
        # permission, either directly or through a group.
        assigned = Permission.objects.filter(
            content_type__app_label=OuterRef("app_label"),
            content_type__model=self.CONTENT_TYPE_MODEL,
            codename=Concat(
                Value("manage_"),
                OuterRef("key"),
                output_field=CharField(),
            ),
        ).filter(
            Q(user=self.user)
            | Q(group__user=self.user)
        )

        return queryset.filter(
            Exists(assigned)
        )

    def all(self) -> QuerySet[AppInstance]:
        return self.apps()

    def has_app(self, app: str | AppInstance) -> bool:
        """Check whether the user can manage an application."""

        if not self.is_authenticated:
            return False

        installed = self._resolve_app(app)

        if not self._is_available(installed):
            return False

        if self.is_superuser:
            return True

        codename = self._management_codename(installed)

        return self.user.has_perm(
            f"{installed.app_label}.{codename}"
        )

    # ------------------------------------------------------------------
    # Application permissions
    # ------------------------------------------------------------------

    def permissions(
        self,
        app: str | AppInstance,
    ) -> QuerySet[Permission]:
        """Return application permissions assigned to the user."""

        if not self.is_authenticated:
            return Permission.objects.none()

        installed = self._resolve_app(app)

        if not self._is_available(installed):
            return Permission.objects.none()

        queryset = Permission.objects.filter(
            content_type__app_label=installed.app_label,
            content_type__model=self.CONTENT_TYPE_MODEL,
        )

        if self.is_superuser:
            return queryset

        return queryset.filter(
            Q(user=self.user)
            | Q(group__user=self.user)
        ).distinct()

    def has_permission(
        self,
        app: str | AppInstance,
        permission: str,
    ) -> bool:
        """Check an application's declared permission."""

        if not self.is_authenticated:
            return False

        installed = self._resolve_app(app)

        if not self._is_available(installed):
            return False

        # Accept both:
        # manage_admissions
        # admissions.manage_admissions

        prefix = f"{installed.app_label}."

        if permission.startswith(prefix):
            permission = permission.removeprefix(prefix)

        elif "." in permission:
            return False

        if not permission:
            return False

        if self.is_superuser:
            return True

        # Ensure the permission belongs to this application's
        # dedicated content type.
        declared = Permission.objects.filter(
            content_type__app_label=installed.app_label,
            content_type__model=self.CONTENT_TYPE_MODEL,
            codename=permission,
        ).exists()

        if not declared:
            return False

        return self.user.has_perm(
            f"{installed.app_label}.{permission}"
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _management_codename(app: AppInstance) -> str:
        return f"manage_{app.key}"

    @staticmethod
    def _is_available(app: AppInstance) -> bool:
        return (
            app.enabled
            and app.status == AppStatus.INSTALLED
        )

    @staticmethod
    def _resolve_app(app: str | AppInstance) -> AppInstance:
        if isinstance(app, AppInstance):
            return app

        try:
            return AppInstance.objects.get(key=app)
        except AppInstance.DoesNotExist:
            raise AppNotRegistered(
                f"Application '{app}' is not registered."
            ) from None
