
from __future__ import annotations

from collections.abc import Iterable

from drf_spectacular.utils import extend_schema
from rest_framework.routers import BaseRouter, DefaultRouter

from .permissions import ApiModelPermissions


class APIRouter(DefaultRouter):
    """
    DjangoSpice API router.

    Features:
        - Model-based route registration.
        - Automatic API permissions.
        - OpenAPI tags.
        - Router composition.
        - Duplicate route detection.
        - Registration metadata.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.registered: list[dict] = []

    # ---------------------------------------------------------
    # Registration
    # ---------------------------------------------------------

    def register(
        self,
        prefix: str,
        viewset,
        basename: str | None = None,
    ) -> None:
        """
        Register a ViewSet.

        All registrations, including ordinary DRF registrations,
        participate in duplicate detection.
        """

        prefix = self._normalize_prefix(prefix)

        if self._is_registered(prefix):
            raise ValueError(
                f"Duplicate API route prefix: {prefix!r}"
            )

        super().register(
            prefix,
            viewset,
            basename=basename,
        )

        self._record(
            prefix,
            viewset,
            basename,
        )

    def register_model(
        self,
        app_label: str,
        model_name: str,
        viewset,
        *,
        basename: str | None = None,
        permission_classes=None,
        swagger_tags: Iterable[str] | None = None,
    ) -> None:
        """
        Register a ViewSet using its application and model names.

        Example:
            router.register_model(
                "students",
                "student",
                StudentViewSet,
            )

        Route:
            /students/student/
        """

        prefix = f"{app_label}/{model_name}"

        self._configure_permissions(
            viewset,
            permission_classes,
        )

        if swagger_tags:
            tags = list(swagger_tags or [app_label.capitalize()])
            viewset = extend_schema(tags=tags)(viewset)

        self.register(
            prefix,
            viewset,
            basename=basename or model_name,
        )

        self.registered[-1].update(
            {
                "app_label": app_label,
                "model_name": model_name,
            }
        )

    def register_viewset(
        self,
        viewset,
        *,
        basename: str | None = None,
        permission_classes=None,
        swagger_tags: Iterable[str] | None = None,
    ) -> None:
        """
        Automatically register a ViewSet from its queryset model.
        """

        queryset = getattr(viewset, "queryset", None)

        if queryset is None:
            raise ValueError(
                f"{viewset.__name__} must define a queryset "
                "to auto-register."
            )

        model = getattr(queryset, "model", None)

        if model is None:
            raise ValueError(
                f"{viewset.__name__}.queryset must expose a model."
            )

        self.register_model(
            model._meta.app_label,
            model._meta.model_name,
            viewset,
            basename=basename,
            permission_classes=permission_classes,
            swagger_tags=swagger_tags,
        )

    # ---------------------------------------------------------
    # Router composition
    # ---------------------------------------------------------

    def include_router(
        self,
        other_router: BaseRouter,
        *,
        namespace: str | None = None,
    ) -> None:
        """
        Include routes from another DRF router.

        Preserves route prefixes and basenames.
        """

        if not isinstance(other_router, BaseRouter):
            raise TypeError(
                "other_router must be an instance of "
                "rest_framework.routers.BaseRouter."
            )

        if other_router is self:
            raise ValueError(
                "A router cannot include itself."
            )

        source_metadata = {
            item["prefix"]: item
            for item in getattr(
                other_router,
                "registered",
                [],
            )
        }

        for prefix, viewset, basename in other_router.registry:

            original_prefix = self._normalize_prefix(prefix)

            if namespace:
                prefix = (
                    f"{namespace.strip('/')}/"
                    f"{original_prefix}"
                )
            else:
                prefix = original_prefix

            prefix = self._normalize_prefix(prefix)

            if self._is_registered(prefix):
                raise ValueError(
                    f"Duplicate API route prefix: {prefix!r}"
                )

            self._configure_permissions(viewset)

            self.register(
                prefix,
                viewset,
                basename=basename,
            )

            metadata = source_metadata.get(original_prefix)

            if metadata:
                self.registered[-1].update(
                    {
                        key: value
                        for key, value in metadata.items()
                        if key not in {
                            "prefix",
                            "viewset",
                            "basename",
                        }
                    }
                )

    def include(
        self,
        routers: Iterable[BaseRouter],
        *,
        namespace: str | None = None,
    ) -> None:
        """
        Include multiple routers.
        """

        for other_router in routers:
            self.include_router(
                other_router,
                namespace=namespace,
            )

    # ---------------------------------------------------------
    # Permissions
    # ---------------------------------------------------------

    def _configure_permissions(
        self,
        viewset,
        permission_classes=None,
    ) -> None:

        if permission_classes is not None:
            viewset.permission_classes = permission_classes

        elif not getattr(viewset, "permission_classes", None):
            viewset.permission_classes = [
                ApiModelPermissions,
            ]

    # ---------------------------------------------------------
    # Metadata
    # ---------------------------------------------------------

    def _record(
        self,
        prefix: str,
        viewset,
        basename: str | None,
    ) -> None:

        model = getattr(
            getattr(viewset, "queryset", None),
            "model",
            None,
        )

        self.registered.append(
            {
                "prefix": prefix,
                "app_label": (
                    model._meta.app_label if model else None
                ),
                "model_name": (
                    model._meta.model_name if model else None
                ),
                "viewset": viewset,
                "basename": basename,
            }
        )

    # ---------------------------------------------------------
    # Utilities
    # ---------------------------------------------------------

    @staticmethod
    def _normalize_prefix(prefix: str) -> str:

        if not isinstance(prefix, str):
            raise TypeError(
                "API route prefix must be a string."
            )

        return "/".join(
            part
            for part in prefix.strip("/").split("/")
            if part
        )

    def _is_registered(self, prefix: str) -> bool:

        normalized = prefix.casefold()

        return any(
            registered_prefix.casefold() == normalized
            for registered_prefix, _, _ in self.registry
        )
