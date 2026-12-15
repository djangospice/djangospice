
from __future__ import annotations

from importlib import import_module
from collections.abc import Iterable

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured
from django.urls import URLPattern, URLResolver

from rest_framework.routers import BaseRouter


def discover_routers(
    *,
    exclude: Iterable[str] | None = None,
) -> list[BaseRouter]:
    """
    Discover API routers from installed Django applications.

    Convention:
        <app_name>.api.urls

    Each API URL module must expose:
        router
        urlpatterns

    Applications without an API module are ignored.

    Args:
        exclude:
            Optional application names to exclude from discovery.
            Matches Django AppConfig.name and AppConfig.label.
    """
    excluded = set(exclude or ())
    routers = []

    for app_config in apps.get_app_configs():
        if (
            app_config.name in excluded
            or app_config.label in excluded
        ):
            continue

        module_name = f"{app_config.name}.api.urls"

        try:
            module = import_module(module_name)

        except ModuleNotFoundError as exc:
            # Ignore only when the missing module is part of
            # the optional API module path itself.
            if exc.name in {
                f"{app_config.name}.api",
                module_name,
            }:
                continue

            raise

        router = getattr(module, "router", None)

        if not isinstance(router, BaseRouter):
            raise ImproperlyConfigured(
                f"{module_name} must expose a valid "
                "BaseRouter instance named 'router'."
            )

        urlpatterns = getattr(module, "urlpatterns", None)

        if not isinstance(urlpatterns, list):
            raise ImproperlyConfigured(
                f"{module_name} must expose urlpatterns as a list."
            )

        if not all(
            isinstance(pattern, (URLPattern, URLResolver))
            for pattern in urlpatterns
        ):
            raise ImproperlyConfigured(
                f"{module_name}.urlpatterns contains invalid "
                "Django URL pattern entries."
            )

        routers.append(router)

    return routers
