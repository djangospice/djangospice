from typing import Any

from django.http import HttpRequest

from djangospice.package.config import AppConfig

from .helpers import get_current_app


def site_metadata(request: HttpRequest) -> dict[str, Any]:
    """Django template context processor for the current application."""
    app_config = get_current_app(request)
    if isinstance(app_config, AppConfig):
        return app_config.to_dict()
    return {}
