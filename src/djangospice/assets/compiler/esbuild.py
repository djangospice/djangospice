
import os
import shutil
import subprocess
from pathlib import Path

from django.conf import settings

from djangospice.assets.conf import get_setting
from djangospice.assets.exceptions import AssetBuildError


SUPPORTED_FORMATS = {"iife", "esm", "cjs"}
SUPPORTED_PLATFORMS = {"browser", "node", "neutral"}


def resolve_esbuild():
    configured = str(get_setting("ESBUILD_BINARY"))
    candidate = shutil.which(configured)

    if candidate:
        return candidate

    base = Path(settings.BASE_DIR)

    names = (
        ("esbuild.cmd", "esbuild.exe", "esbuild")
        if os.name == "nt"
        else ("esbuild",)
    )

    for name in names:
        local = base / "node_modules" / ".bin" / name

        if local.is_file():
            return str(local)

    raise AssetBuildError(
        "Could not find esbuild. Install it with "
        "`npm install --save-dev esbuild` "
        "or configure DJANGOSPICE_ASSETS['ESBUILD_BINARY']."
    )


def run_esbuild(
    entrypoint,
    output_file,
    *,
    kind="js",
    minify=False,
    sourcemap=False,
    format=None,
    platform=None,
    target=None,
):
    """Execute esbuild."""

    args = [
        resolve_esbuild(),
        str(entrypoint),
        "--bundle",
        f"--outfile={output_file}",
        "--log-level=warning",
    ]

    if kind == "js":
        format = format or get_setting("FORMAT")
        platform = platform or get_setting("PLATFORM")
        target = target or get_setting("TARGET")

        if format not in SUPPORTED_FORMATS:
            raise AssetBuildError(
                f"Unsupported JavaScript format: {format}"
            )

        if platform not in SUPPORTED_PLATFORMS:
            raise AssetBuildError(
                f"Unsupported JavaScript platform: {platform}"
            )

        args.extend([
            f"--format={format}",
            f"--platform={platform}",
            f"--target={target}",
        ])

        global_name = get_setting("GLOBAL_NAME")

        if global_name and format == "iife":
            args.append(f"--global-name={global_name}")

    elif kind == "css":
        args.extend([
            f"--target={get_setting('TARGET')}",
            "--asset-names=assets/[name]-[hash]",
        ])

    else:
        raise AssetBuildError(
            f"Unsupported esbuild asset kind: {kind}"
        )

    if minify:
        args.append("--minify")

    if sourcemap:
        args.append("--sourcemap")

    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            check=False,
        )

    except OSError as exc:
        raise AssetBuildError(
            f"Unable to execute esbuild: {exc}"
        ) from exc

    if result.returncode:
        raise AssetBuildError(
            f"esbuild failed:\n"
            f"{(result.stderr or result.stdout).strip()}"
        )

    return result
