def is_djangospice(config) -> bool:
    """
    Identify Djangospice applications and extensions.
    """
    return getattr(config, "__djangospice__", False) is True


def get_valid_url(url: str) -> str:
    """
    Normalize and validate an application URL prefix.
    """

    if not isinstance(url, str):
        raise TypeError("Application URL must be a string.")

    url = url.strip().strip("/")

    if not url:
        return ""

    url = url.replace("_", "-")

    segments = url.split("/")

    if any(not segment for segment in segments):
        raise ValueError(
            f"Invalid application URL: {url!r}"
        )

    return f"{url}/"


def get_app_configs():
    """
    Return installed Djangospice applications in discovery order.

    Priority:
        1. djangospice.spice
        2. Other Djangospice applications alphabetically
    """

    from django.apps import apps
    from djangospice.spice.apps import SpiceConfig

    return sorted(
        (
            config
            for config in apps.get_app_configs()
            if is_djangospice(config)
        ),
        key=lambda config: (
            config.name != SpiceConfig.name,
            config.label,
        ),
    )