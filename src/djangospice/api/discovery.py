from __future__ import annotations

from importlib import import_module

from django.apps import apps

from django.core.exceptions import ImproperlyConfigured
from rest_framework.routers import BaseRouter


def discover_routers() -> list[BaseRouter]:
    """
    Discover API routers from installed Django applications.

    Convention:
        <app_name>.api.urls

    Each API URL module must expose:
        router
        urlpatterns
    """

    routers = []

    for app_config in apps.get_app_configs():

        module_name = f"{app_config.name}.api.urls"

        try:
            module = import_module(module_name)

        except ModuleNotFoundError as exc:

            # Applications without an API package are ignored.
            if exc.name in {
                f"{app_config.name}.api",
                module_name,
            }:
                continue

            # Do not hide missing dependencies or broken imports.
            raise

        router = getattr(module, "router", None)

        if router is None:
            raise ImproperlyConfigured(
                f"{module_name} must expose a 'router' instance."
            )

        if not isinstance(router, BaseRouter):
            raise TypeError(
                f"{module_name}.router must be an instance "
                "of rest_framework.routers.BaseRouter."
            )

        urlpatterns = getattr(module, "urlpatterns", None)

        if not isinstance(urlpatterns, list):
            raise ImproperlyConfigured(
                f"{module_name} must define urlpatterns as a list."
            )

        routers.append(router)

    return routers

