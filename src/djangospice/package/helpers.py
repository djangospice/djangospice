def is_djangospice_app(config) -> bool:
    """
    Identify Djangospice applications and extensions.
    """
    return getattr(config, "djangospice_app", False) is True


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