
import asyncio

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError

from djangospice.assets.exceptions import AssetBuildError
from djangospice.assets.compiler.builder import build, clean
from djangospice.assets.compiler.watcher import run_watcher
from djangospice.assets.discovery.apps import discover_assets, discover_app_asset
from djangospice.package.helpers import get_app_configs


class Command(BaseCommand):
    help = "Discover, build, watch, and manage Djangospice assets."

    def add_arguments(self, parser):
        subparsers = parser.add_subparsers(
            dest="action",
            required=True,
        )

        build_parser = subparsers.add_parser(
            "build",
            help="Build unified JS, public app module and CSS assets.",
        )

        mode = build_parser.add_mutually_exclusive_group()

        mode.add_argument(
            "--development",
            action="store_true",
        )

        mode.add_argument(
            "--production",
            action="store_true",
        )

        subparsers.add_parser(
            "discover",
            help="List discovered app asset entry points.",
        )

        subparsers.add_parser(
            "clean",
            help="Remove generated assets.",
        )

        subparsers.add_parser(
            "watch",
            help="Watch source files and run development HMR.",
        )

    def handle(self, *args, **options):
        action = options["action"]

        if action == "discover":
            self.discover()
            return

        if action == "clean":
            count = clean()
            self.stdout.write(
                self.style.SUCCESS(
                    f"Removed {count} generated file(s)."
                )
            )
            return

        if action == "watch":
            self.watch()
            return

        if action == "build":
            self.build(options)
            return

    def discover(self):
        """Display discovered JavaScript and CSS entry points."""

        entries = discover_assets()

        discovered = {
            item["app"]: item
            for item in entries
        }

        app_count = 0

        self.stdout.write("\nDiscovered application assets:\n")

        for app_config in get_app_configs():
            label = app_config.label
            item = discovered.get(label, {})

            app_asset = discover_app_asset(app_config)

            js = item.get("js")
            css = item.get("css")

            if not js and not app_asset and not css:
                continue

            app_count += 1

            self.stdout.write(
                self.style.HTTP_INFO(f"  {label}")
            )

            self.stdout.write(f"    JavaScript : {js or '-'}")
            self.stdout.write(f"    App module : {app_asset or '-'}")
            self.stdout.write(f"    CSS        : {css or '-'}")

            self.stdout.write("")

        self.stdout.write(
            self.style.SUCCESS(
                f"Discovered {app_count} application(s)."
            )
        )

    def watch(self):
        """Run the development asset watcher."""

        try:
            asyncio.run(run_watcher())

        except KeyboardInterrupt:
            self.stdout.write(
                "\nStopped Djangospice asset watcher."
            )

        except Exception as exc:
            raise CommandError(str(exc)) from exc

    def build(self, options):
        """Build and report generated assets."""

        try:
            result = build(
                development=options["development"],
                production=options["production"],
            )

        except AssetBuildError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                "Djangospice assets built successfully."
            )
        )

        self.stdout.write(
            f"JavaScript bundle: {result['js'] or 'none'}"
        )

        self.stdout.write(
            f"Application module: {result['app'] or 'none'}"
        )

        self.stdout.write(
            f"CSS: {result['css'] or 'none'}"
        )

        self.stdout.write(
            f"Apps: {', '.join(result['apps']) or 'none'}"
        )

        self.stdout.write(
            f"Manifest: {result['manifest']}"
        )
