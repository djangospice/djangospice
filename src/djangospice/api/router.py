
from __future__ import annotations

from collections.abc import Iterable

from drf_spectacular.utils import extend_schema
from rest_framework import api_settings
from rest_framework.permissions import BasePermission
from rest_framework.routers import BaseRouter, DefaultRouter

from .permissions import ModelPermission


class APIRouter(DefaultRouter):
    """
    Djangospice API router.

    Features:
        - Model-based route registration.
        - Automatic API permissions.
        - OpenAPI tags.
        - Router composition.
        - Duplicate route and basename detection.
        - Registration metadata.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._registration_metadata: dict[str, dict] = {}

    # ---------------------------------------------------------
    # Registration
    # ---------------------------------------------------------

    @property
    def registered(self) -> list[dict]:
        """Return metadata for all registered ViewSets."""
        records = []

        for prefix, viewset, basename in self.registry:
            model = self._get_viewset_model(viewset)

            metadata = {
                "prefix": prefix,
                "app_label": model._meta.app_label if model else None,
                "model_name": model._meta.model_name if model else None,
                "viewset": viewset,
                "basename": basename,
            }

            metadata.update(
                self._registration_metadata.get(prefix, {})
            )

            records.append(metadata)

        return records

    def register(
        self,
        prefix: str,
        viewset,
        basename: str | None = None,
        *,
        permission_classes=None,
        swagger_tags: Iterable[str] | None = None,
    ) -> None:
        """
        Register a ViewSet.

        Duplicate prefixes and basenames are rejected.
        ViewSet configuration is applied through an isolated
        subclass to avoid mutating the supplied class.
        """
        prefix = self._normalize_prefix(prefix)

        self._validate_viewset(viewset)

        basename = (
            basename
            if basename is not None
            else self.get_default_basename(viewset)
        )

        self._validate_registration(prefix, basename)

        prepared_viewset = self._prepare_viewset(
            viewset,
            permission_classes=permission_classes,
            swagger_tags=swagger_tags,
        )

        super().register(
            prefix,
            prepared_viewset,
            basename=basename,
        )

        self._record(
            prefix,
            prepared_viewset,
            basename,
        )

        metadata = {}

        if swagger_tags:
            metadata["swagger_tags"] = list(
                [swagger_tags]
                if isinstance(swagger_tags, str)
                else swagger_tags
            )

        self._registration_metadata[prefix] = metadata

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
        Register a ViewSet using application and model names.

        Example:
            router.register_model(
                "students",
                "student",
                StudentViewSet,
            )

        Route:
            /students/student/
        """
        if not app_label or not model_name:
            raise ValueError(
                "app_label and model_name are required."
            )

        prefix = f"{app_label}/{model_name}"

        self.register(
            prefix,
            viewset,
            basename=(
                basename if basename is not None else model_name
            ),
            permission_classes=permission_classes,
            swagger_tags=swagger_tags,
        )

        self._registration_metadata[prefix].update(
            {
                "app_label": app_label,
                "model_name": model_name,
            }
        )

    def register_viewset(
        self,
        viewset,
        *,
        model=None,
        basename: str | None = None,
        permission_classes=None,
        swagger_tags: Iterable[str] | None = None,
    ) -> None:
        """
        Automatically register a ViewSet using its model.

        The model can be inferred from queryset or serializer_class.
        Supply model explicitly when neither exposes it.
        """
        self._validate_viewset(viewset)

        model = model or self._get_viewset_model(viewset)

        if model is None:
            raise ValueError(
                f"Cannot determine the model for "
                f"{viewset.__name__}. Supply model explicitly."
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
        Include registrations from another router.

        Namespace adds a URL path prefix. It does not create
        a Django URL namespace.

        All prefixes and basenames are validated before
        registrations are added.
        """
        if not isinstance(other_router, BaseRouter):
            raise TypeError(
                "other_router must be a BaseRouter instance."
            )

        if other_router is self:
            raise ValueError(
                "A router cannot include itself."
            )

        namespace = (
            self._normalize_prefix(namespace)
            if namespace
            else ""
        )

        source_metadata = {
            item["prefix"]: item
            for item in getattr(other_router, "registered", [])
        }

        existing_prefixes = {
            prefix.casefold()
            for prefix, _, _ in self.registry
        }

        existing_basenames = {
            basename.casefold()
            for _, _, basename in self.registry
        }

        pending = []

        # Validate every registration before changing this router.
        for original_prefix, viewset, basename in other_router.registry:
            original_prefix = self._normalize_prefix(
                original_prefix
            )

            prefix = (
                f"{namespace}/{original_prefix}"
                if namespace and original_prefix
                else namespace or original_prefix
            )

            prefix = self._normalize_prefix(prefix)

            self._validate_viewset(viewset)

            if prefix.casefold() in existing_prefixes:
                raise ValueError(
                    f"Duplicate API route prefix: {prefix!r}"
                )

            if basename.casefold() in existing_basenames:
                raise ValueError(
                    f"Duplicate API basename: {basename!r}"
                )

            existing_prefixes.add(prefix.casefold())
            existing_basenames.add(basename.casefold())

            pending.append(
                (original_prefix, prefix, viewset, basename)
            )

        # Commit after successful validation.
        for original_prefix, prefix, viewset, basename in pending:
            self.register(
                prefix,
                viewset,
                basename=basename,
            )

            source = source_metadata.get(original_prefix)

            if source:
                additional_metadata = {
                    key: value
                    for key, value in source.items()
                    if key not in {
                        "prefix",
                        "viewset",
                        "basename",
                    }
                }

                self._registration_metadata[prefix].update(
                    additional_metadata
                )

    def include(
        self,
        routers: Iterable[BaseRouter],
        *,
        namespace: str | None = None,
    ) -> None:
        """Include multiple routers."""
        for other_router in routers:
            self.include_router(
                other_router,
                namespace=namespace,
            )

    # ---------------------------------------------------------
    # ViewSet preparation
    # ---------------------------------------------------------

    @staticmethod
    def _validate_viewset(viewset) -> None:
        if not isinstance(viewset, type):
            raise TypeError("viewset must be a class.")

    def _prepare_viewset(
        self,
        viewset,
        *,
        permission_classes=None,
        swagger_tags=None,
    ):
        """
        Prepare an isolated ViewSet subclass.

        The original ViewSet class is never modified.
        """
        if permission_classes is None:
            current_permissions = getattr(
                viewset,
                "permission_classes",
                None,
            )

            if current_permissions is api_settings.DEFAULT_PERMISSION_CLASSES:
                permission_classes = [ModelPermission]
            else:
                permission_classes = current_permissions

        if permission_classes is None:
            permission_classes = [ModelPermission]

        if isinstance(permission_classes, type):
            permission_classes = [permission_classes]

        if not isinstance(permission_classes, (list, tuple)):
            raise TypeError(
                "permission_classes must be a class, list or tuple."
            )

        for permission in permission_classes:
            if not isinstance(permission, type) or not issubclass(
                permission,
                BasePermission,
            ):
                raise TypeError(
                    "Every permission must inherit from BasePermission."
                )

        tags = None

        if swagger_tags:
            tags = (
                [swagger_tags]
                if isinstance(swagger_tags, str)
                else list(swagger_tags)
            )

        attrs = {
            "__module__": viewset.__module__,
            "permission_classes": list(permission_classes),
        }

        prepared = type(
            f"{viewset.__name__}APIRegistration",
            (viewset,),
            attrs,
        )

        if tags:
            prepared = extend_schema(tags=tags)(prepared)

        return prepared

    # ---------------------------------------------------------
    # Registration metadata
    # ---------------------------------------------------------

    def _record(
        self,
        prefix: str,
        viewset,
        basename: str,
    ) -> None:
        self._registration_metadata.setdefault(prefix, {})

    @staticmethod
    def _get_viewset_model(viewset):
        """Infer the model from a ViewSet."""
        queryset = getattr(viewset, "queryset", None)
        model = getattr(queryset, "model", None)

        if model is not None:
            return model

        serializer_class = getattr(
            viewset,
            "serializer_class",
            None,
        )

        serializer_meta = getattr(
            serializer_class,
            "Meta",
            None,
        )

        return getattr(serializer_meta, "model", None)

    # ---------------------------------------------------------
    # Validation and utilities
    # ---------------------------------------------------------

    def _validate_registration(
        self,
        prefix: str,
        basename: str,
    ) -> None:
        if self._is_registered(prefix):
            raise ValueError(
                f"Duplicate API route prefix: {prefix!r}"
            )

        if any(
            existing_basename.casefold() == basename.casefold()
            for _, _, existing_basename in self.registry
        ):
            raise ValueError(
                f"Duplicate API basename: {basename!r}"
            )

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
