
from pathlib import Path, PurePosixPath

from django.apps import apps
from django.contrib.staticfiles import finders

from djangospice.assets.conf import get_setting
from djangospice.package.helpers import get_app_configs, is_djangospice


ASSET_TYPES = {
    "js": "js",
    "javascript": "js",
    "css": "css",
    "stylesheet": "css",
    "styles": "css",
}

ASSET_TYPE_ERROR = (
    "Unsupported asset type. "
    "Expected js, javascript, css, stylesheet, or styles."
)


def _normalize_asset_type(asset_type):
    try:
        return ASSET_TYPES[asset_type.lower()]
    except (AttributeError, KeyError):
        raise ValueError(ASSET_TYPE_ERROR) from None


def _find(relative_path):
    matches = finders.find(relative_path, all=True)

    if not matches:
        return None

    paths = {
        str(Path(path).resolve())
        for match in matches
        for path in (
            match if isinstance(match, (list, tuple))
            else (match,)
        )
    }

    return min(paths) if paths else None


def _asset_path(app_config, entrypoint):
    return _find(
        PurePosixPath(
            app_config.label,
            entrypoint,
        ).as_posix()
    )


def get_entrypoint(app_config, asset_type):
    """
    Resolve an app's standard JS or CSS entry point.
    """

    asset_type = _normalize_asset_type(asset_type)

    setting = (
        "JS_ENTRYPOINT"
        if asset_type == "js"
        else "CSS_ENTRYPOINT"
    )

    return _asset_path(
        app_config,
        get_setting(setting),
    )


def discover_app_asset(app_config):
    """
    Discover an app's public ES module entry point.
    """

    return _asset_path(
        app_config,
        get_setting("APP_ENTRYPOINT"),
    )


def discover_assets():
    """
    Discover installed Djangospice applications and their
    optional JS/CSS entry points.
    """

    js_entrypoint = get_setting("JS_ENTRYPOINT")
    css_entrypoint = get_setting("CSS_ENTRYPOINT")

    result = []

    for app_config in get_app_configs():
        js = _asset_path(app_config, js_entrypoint)
        css = _asset_path(app_config, css_entrypoint)

        if js or css:
            result.append({
                "app": app_config.label,
                "js": js,
                "css": css,
            })

    return result


def discover_entrypoints(
    asset_type="js",
    *,
    app_label=None,
    include_non_djangospice=False,
):
    """
    Discover asset entry points from installed Django applications.

    Returns:
        list[tuple[str, str]]:
            [(app_label, absolute_entrypoint_path), ...]
    """

    asset_type = _normalize_asset_type(asset_type)

    app_configs = (
        apps.get_app_configs()
        if include_non_djangospice
        else get_app_configs()
    )

    return [
        (config.label, entrypoint)
        for config in app_configs
        if not app_label or config.label == app_label
        if (
            include_non_djangospice
            or is_djangospice(config)
        )
        if (
            entrypoint := get_entrypoint(config, asset_type)
        ) is not None
    ]


def watch_roots():
    """
    Return unique static asset directories to watch.
    """

    roots = set()

    for item in discover_assets():
        for kind in ("js", "css"):
            if source := item[kind]:
                roots.add(
                    str(Path(source).parents[1])
                )

    for app_config in get_app_configs():
        if source := discover_app_asset(app_config):
            roots.add(
                str(Path(source).parents[1])
            )

    return sorted(roots)
