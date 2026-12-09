from __future__ import annotations

from django.apps import apps
from django.http import HttpRequest
from django.urls import resolve


def get_current_app(request: HttpRequest):
    try:
        match = resolve(request.path_info)
    except Exception:
        return None

    # 1. Try the URL namespace.
    namespaces = reversed(match.namespaces)

    for namespace in namespaces:
        try:
            return apps.get_app_config(namespace)
        except LookupError:
            continue

    # 2. Resolve using the actual view module.
    view_class = match.func.view_class
    view_module = view_class.__module__ if view_class else match.func.__module__

    for app in apps.get_app_configs():
        if (
            view_module == app.name
            or view_module.startswith(f"{app.name}.")
        ):
            return app

    return None


