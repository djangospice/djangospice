
from pathlib import Path

from django.apps import apps
from django.conf import settings

from djangospice.package.helpers import is_djangospice


GENERATED_DIR = Path(settings.BASE_DIR) / "static" / "css"


def discover_tailwind_sources():
    """
    Discover template directories belonging to registered
    Djangospice applications.
    """

    sources = set()

    for app_config in apps.get_app_configs():

        if not is_djangospice(app_config):
            continue

        if not getattr(app_config, "discover_sources", False):
            continue

        app_path = Path(app_config.path)

        templates = app_path / "templates"

        if templates.is_dir():
            sources.add(templates.resolve())

    return sorted(sources)


def generate_tailwind_sources():
    """
    Generate Tailwind CSS v4 source directives.
    """

    return "\n".join(
        f'@source "{path.as_posix()}";'
        for path in discover_tailwind_sources()
    )


def write_tailwind_sources():
    """
    Generate Tailwind CSS source directives for installed apps.
    """

    GENERATED_DIR.mkdir(parents=True, exist_ok=True)

    output = GENERATED_DIR / "sources.css"

    output.write_text(
        generate_tailwind_sources(),
        encoding="utf-8",
    )

    return output
