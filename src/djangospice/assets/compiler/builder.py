
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

from django.apps import apps

from djangospice.assets.compiler.entrypoint import write_entrypoint
from djangospice.assets.compiler.esbuild import run_esbuild
from djangospice.assets.conf import get_build_root, get_setting
from djangospice.assets.discovery.apps import (
    discover_entrypoints,
    discover_app_asset,
)
from djangospice.assets.exceptions import AssetBuildError
from djangospice.package.helpers import is_djangospice_app


def _sha256(path):
    digest = hashlib.sha256()

    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def _compile(
    sources,
    temp_dir,
    *,
    name,
    kind,
    minify,
    sourcemap,
    format=None,
    reexport=False,
):
    """Compile JavaScript or CSS entry points."""

    temp_dir = Path(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)

    entrypoint = write_entrypoint(
        sources,
        temp_dir / f"{name}-entry.js",
        kind=kind,
        reexport=reexport,
    )

    output = temp_dir / f"{name}.js"

    run_esbuild(
        entrypoint,
        output,
        kind=kind,
        minify=minify,
        sourcemap=sourcemap,
        format=format,
    )

    expected_output = (
        output if kind == "js"
        else output.with_suffix(".css")
    )

    if not expected_output.exists():
        raise AssetBuildError(
            f"esbuild did not produce expected {kind.upper()} output: "
            f"{expected_output}"
        )

    return expected_output


def _publish_hashed(source, output_dir, prefix, extension):
    """Publish an output using its content hash."""

    digest = _sha256(source)[:12]

    filename = f"{prefix}_{digest}.{extension}"
    destination = output_dir / filename

    shutil.copy2(source, destination)

    return filename


def _publish_fixed(source, output_dir, filename):
    """Publish an output using a stable filename."""

    destination = output_dir / filename
    destination.parent.mkdir(parents=True, exist_ok=True)

    shutil.copy2(source, destination)

    return filename


def _publish_sourcemap(source, output_dir, filename):
    """Publish a source map alongside its corresponding asset."""

    if not source.exists():
        return None

    map_filename = f"{filename}.map"

    shutil.copy2(
        source,
        output_dir / map_filename,
    )

    return map_filename


def _discover_app_sources():
    """Discover public app.js module entry points."""

    discovered = []

    for app_config in apps.get_app_configs():
        if not is_djangospice_app(app_config):
            continue

        source = discover_app_asset(app_config)

        if source:
            discovered.append((
                app_config.label,
                source,
            ))

    return discovered


def _publish_build(
    *,
    js_output,
    app_output,
    css_output,
    output_dir,
    sourcemap,
):
    """Publish compiled assets after successful compilation."""

    published = {
        "js": None,
        "app": None,
        "css": None,
    }

    if js_output:
        published["js"] = _publish_hashed(
            js_output,
            output_dir,
            Path(get_setting("JS_OUTPUT_NAME")).stem.replace(".js", ""),
            "js",
        )

        if sourcemap:
            _publish_sourcemap(
                Path(str(js_output) + ".map"),
                output_dir,
                published["js"],
            )

    if app_output:
        published["app"] = _publish_fixed(
            app_output,
            output_dir,
            get_setting("APP_OUTPUT_NAME"),
        )

        if sourcemap:
            _publish_sourcemap(
                Path(str(app_output) + ".map"),
                output_dir,
                published["app"],
            )

    if css_output:
        published["css"] = _publish_hashed(
            css_output,
            output_dir,
            Path(get_setting("CSS_OUTPUT_NAME")).stem,
            "css",
        )

        if sourcemap:
            _publish_sourcemap(
                Path(str(css_output) + ".map"),
                output_dir,
                published["css"],
            )

    return published


def build(*, development=False, production=False):
    """Build unified JavaScript, public ES module and CSS assets."""

    if development and production:
        raise AssetBuildError(
            "Development and production modes are mutually exclusive."
        )

    js_sources = discover_entrypoints(asset_type="js")
    app_sources = _discover_app_sources()
    css_sources = discover_entrypoints(asset_type="css")

    if not js_sources and not app_sources and not css_sources:
        raise AssetBuildError(
            "No Djangospice JavaScript or CSS entry points found."
        )

    if len(app_sources) > 1:
        raise AssetBuildError(
            "Multiple public app.js entry points were discovered. "
            "Only one public application module can be published."
        )

    build_root = get_build_root()

    output_dir = build_root / get_setting("OUTPUT_DIR")
    output_dir.mkdir(parents=True, exist_ok=True)

    minify = production or (
        not development and bool(get_setting("MINIFY"))
    )

    sourcemap = development or (
        not production and bool(get_setting("SOURCEMAP"))
    )

    with tempfile.TemporaryDirectory(
        prefix="djangospice-assets-"
    ) as temporary_directory:

        temporary_directory = Path(temporary_directory)

        js_output = None
        app_output = None
        css_output = None

        # Automatic IIFE bundle.
        if js_sources:
            js_output = _compile(
                js_sources,
                temporary_directory / "javascript",
                name="bundle",
                kind="js",
                minify=minify,
                sourcemap=sourcemap,
                format=get_setting("FORMAT"),
            )

        # Public ES module.
        if app_sources:
            app_output = _compile(
                app_sources,
                temporary_directory / "application",
                name="app",
                kind="js",
                minify=minify,
                sourcemap=sourcemap,
                format=get_setting("APP_FORMAT"),
                reexport=True,
            )

        # Stylesheets.
        if css_sources:
            css_output = _compile(
                css_sources,
                temporary_directory / "stylesheets",
                name="stylesheet",
                kind="css",
                minify=minify,
                sourcemap=sourcemap,
            )

        # All compilations must succeed before publication.
        published = _publish_build(
            js_output=js_output,
            app_output=app_output,
            css_output=css_output,
            output_dir=output_dir,
            sourcemap=sourcemap,
        )

    js_filename = published["js"]
    app_filename = published["app"]
    css_filename = published["css"]

    # Update manifest after successful compilation and publication.
    manifest_path = output_dir / "manifest.json"

    manifest = {
        "version": 2,
        "js": {
            "main": js_filename,
            "app": app_filename,
        },
        "css": {
            "main": css_filename,
        },
        "apps": sorted({
            label
            for label, _ in (
                js_sources + app_sources + css_sources
            )
        }),
        "source_count": {
            "js": len(js_sources),
            "app": len(app_sources),
            "css": len(css_sources),
        },
    }

    temporary_manifest = manifest_path.with_suffix(".json.tmp")

    temporary_manifest.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    temporary_manifest.replace(manifest_path)

    return {
        "js": js_filename,
        "app": app_filename,
        "css": css_filename,
        "manifest": str(manifest_path),
        "apps": manifest["apps"],
        "source_count": manifest["source_count"],
        "minified": minify,
        "sourcemap": sourcemap,
    }


def clean():
    """Remove generated Djangospice assets and manifest."""

    output_dir = (
        get_build_root() / get_setting("OUTPUT_DIR")
    )

    if not output_dir.exists():
        return 0

    removed = 0

    prefixes = (
        "bundle_",
        "djangospice_",
        "app.js",
        "app.js.map",
    )

    for path in output_dir.iterdir():
        if not path.is_file():
            continue

        if (
            path.name.startswith(prefixes)
            or path.name == "manifest.json"
        ):
            path.unlink()
            removed += 1

    return removed
