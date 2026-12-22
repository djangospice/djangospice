from __future__ import annotations

import os
import sys
from logging import getLogger
from typing import ClassVar

from django.apps import AppConfig as DjangoAppConfig
from django.templatetags.static import static

from .helpers import get_valid_url
from .dependency import Dependency
from .module import Module
from .permission import Permission


logger = getLogger(__name__)


class AppConfig(DjangoAppConfig):
    """Base configuration for Djangospice applications."""
    default = False
    register_app = False
    djangospice_app = True
    prefix_urls = True
    namespace_urls = True

    app_enabled: ClassVar[bool] = True
    app_key: ClassVar[str | None] = None
    app_name: ClassVar[str | None] = None
    app_version: ClassVar[str | None] = None
    app_package: ClassVar[str | None] = None
    app_description: ClassVar[str] = ""
    app_author: ClassVar[str] = ""
    app_icon: ClassVar[str | None] = None
    app_url: ClassVar[str | None] = None
    app_homepage: ClassVar[str | None] = None
    app_dependencies: ClassVar[tuple[Dependency, ...]] = ()
    app_permissions: ClassVar[tuple[Permission, ...]] = ()

    namespace: ClassVar[str | None] = None

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

        # Automatically make concrete configurations discoverable.
        cls.default = True

        cls._configure_name()
        cls._configure_namespace()
        cls._configure_verbose_name()
        cls._configure_app_identity()
        cls._configure_app_url()
        cls._configure_app_icon()

    @classmethod
    def _configure_name(cls) -> None:
        """
        Automatically determine the Django application import path.

        Resolution priority:
            1. Explicitly declared name.
            2. Python package containing the AppConfig class.
            3. Parent package of the class module.
        """

        # Respect explicitly declared application names.
        name = cls.__dict__.get("name")

        if isinstance(name, str) and name.strip():
            cls.name = name.strip()
            return

        # Discover the package containing this AppConfig.
        module = sys.modules.get(cls.__module__)
        package = getattr(module, "__package__", None)

        if isinstance(package, str) and package.strip():
            cls.name = package
            return

        # Fallback to the parent Python module.
        module_path = cls.__module__
        cls.name = module_path.rpartition(".")[0] or module_path

    @classmethod
    def _configure_namespace(cls) -> None:
        """Automatically determine the application namespace."""
        namespace = cls.__dict__.get("namespace")

        if isinstance(namespace, str) and namespace.strip():
            cls.namespace = namespace.strip().strip(":")
            return

        label = cls.__dict__.get("label")

        if isinstance(label, str) and label.strip():
            cls.namespace = label.strip()
            return

        app_path = cls.__dict__.get("name")

        if isinstance(app_path, str) and app_path.strip():
            cls.namespace = app_path.rsplit(".", 1)[-1].strip()
            return

        cls.namespace = cls.__name__.removesuffix("Config").lower()

    @classmethod
    def _configure_verbose_name(cls) -> None:
        """Automatically determine the application's display name."""
        if "verbose_name" in cls.__dict__:
            return

        app_name = cls.__dict__.get("app_name")

        if isinstance(app_name, str) and app_name.strip():
            cls.verbose_name = app_name.strip()
            return

        cls.verbose_name = cls._humanize(
            cls.namespace or cls.__name__.removesuffix("Config")
        )

    @classmethod
    def _configure_app_url(cls) -> None:
        """
        Automatically configure the application's URL prefix.

        URL conventions:
            - No leading slash.
            - Always ends with a trailing slash.
            - Uses hyphens instead of underscores.
            - Explicit app_url takes precedence over namespace.
        """

        url = cls.__dict__.get("app_url")

        if not url:
            url = cls.namespace

        if not url:
            cls.app_url = ""
            return

        cls.app_url = get_valid_url(url)


    @classmethod
    def _configure_app_icon(cls) -> None:
        """Automatically determine the application's icon URL."""
        icon = cls.__dict__.get("app_icon")

        if not icon:
            cls.app_icon = f"/static/{cls.namespace}/icon.png"
            return

        if icon.startswith("/static/"):
            cls.app_icon = icon
            return

        if "/" in icon or "\\" in icon:
            cls.app_icon = f"/static/{icon.replace('\\', '/')}"
            return

        cls.app_icon = f"/static/{cls.namespace}/{icon}"

    @classmethod
    def _configure_app_identity(cls) -> None:
        """
        Automatically configure the application's identity.

        Defaults:
            app_key: Generated from namespace.
            app_name: Generated from verbose_name.
        """

        # Generate application registry key.
        app_key = cls.__dict__.get("app_key")

        if not isinstance(app_key, str) or not app_key.strip():
            cls.app_key = cls.namespace

        # Generate application display name.
        app_name = cls.__dict__.get("app_name")

        if not isinstance(app_name, str) or not app_name.strip():
            cls.app_name = cls.verbose_name

    @classmethod
    def _get_icon_path(cls, icon: str) -> str:
        """
        Return the static asset path for the application icon.

        This does not resolve the path through Django's staticfiles
        system and is therefore safe during application import.
        """
        if not icon:
            icon = "icon.png"

        if "/" in icon or "\\" in icon:
            return icon.replace("\\", "/")

        return os.path.join(
            cls.namespace,
            icon,
        ).replace("\\", "/")

    @classmethod
    def get_icon_url(cls) -> str:
        """
        Resolve the application's icon path to its static URL.

        This method should only be called after Django has initialized
        its application registry.
        """
        return static(cls.app_icon or cls._get_icon_path("icon.png"))

    @staticmethod
    def _humanize(value: str) -> str:
        """Convert an identifier into a human-readable name."""
        return value.replace("_", " ").replace("-", " ").title()

    def has_app_key(self) -> bool:
        """Return whether this application declares a registry key."""
        return isinstance(self.app_key, str) and bool(self.app_key.strip())

    def load_module(self, module):
        Module.discover(module)

    @property
    def pascal_label(self):
        if self.app_url is not None:
            return self.app_url
        return self.label.replace('_', '-')        

    @property
    def url_prefix(self):
        if self.prefix_urls:
            return get_valid_url(f"{self.pascal_label}")
        else:
            return ""

    def get_permissions(self) -> list[Permission]:
        default =  [
            Permission(
                codename=f"manage_{self.app_key}",
                name=f"Can manage {self.app_name}",
            ),
        ]

        return [
            *default,
            *self.app_permissions,
        ]

    @staticmethod
    def middleware(middleware):
        """
        Register one or multiple middleware classes
        in Django's MIDDLEWARE setting.
        """

        from django.conf import settings

        if isinstance(middleware, str):
            middleware = [middleware]

        if not isinstance(middleware, (list, tuple)):
            raise TypeError(
                "Middleware must be a string, list or tuple."
            )

        existing = list(settings.MIDDLEWARE)

        for item in middleware:

            if not isinstance(item, str):
                raise TypeError(
                    "Middleware entries must be dotted import paths."
                )

            if item not in existing:
                existing.append(item)

        settings.MIDDLEWARE = tuple(existing)
    

    def to_dict(self) -> dict:
        """Return application metadata as a dictionary."""

        return {
            "app_name": self.app_name,
            "app_label": self.label,
            "app_key": self.app_key,
            "app_title": self.verbose_name,
            "app_version": self.app_version,
            "app_package": self.app_package,
            "app_description": self.app_description,
        }

