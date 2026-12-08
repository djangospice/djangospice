
from django.core.management.base import BaseCommand, CommandError

from djangospice.spice.asgi import get_asgi_application


class Command(BaseCommand):
    """Start the Djangospice ASGI development server."""

    help = "Start the Djangospice ASGI development server."

    def add_arguments(self, parser):
        parser.add_argument("--host", default="127.0.0.1")
        parser.add_argument("--port", type=int, default=8000)
        parser.add_argument("--workers", type=int, default=1)
        parser.add_argument("--reload", action="store_true")

        parser.add_argument(
            "--log-level",
            choices=[
                "critical", "error", "warning",
                "info", "debug", "trace",
            ],
            default="info",
        )

        parser.add_argument("--access-log", action="store_true")
        parser.add_argument("--proxy-headers", action="store_true")

        parser.add_argument(
            "--forwarded-allow-ips",
            default="127.0.0.1",
        )

    def handle(self, *args, **options):
        host = options["host"]
        port = options["port"]
        workers = options["workers"]
        reload = options["reload"]

        if not 1 <= port <= 65535:
            raise CommandError(
                "Port must be between 1 and 65535."
            )

        if workers < 1:
            raise CommandError(
                "Workers must be at least 1."
            )

        if reload and workers > 1:
            raise CommandError(
                "--reload cannot be used with multiple workers."
            )

        try:
            application = get_asgi_application()

            import uvicorn

        except ImportError as exc:
            raise CommandError(
                'Uvicorn is required. Install it with: '
                'pip install "uvicorn[standard]"'
            ) from exc

        except Exception as exc:
            raise CommandError(
                f"Unable to resolve ASGI application: {exc}"
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Starting Djangospice ASGI server at "
                f"http://{host}:{port}"
            )
        )

        uvicorn.run(
            application,
            host=host,
            port=port,
            workers=workers,
            reload=reload,
            log_level=options["log_level"],
            access_log=options["access_log"],
            proxy_headers=options["proxy_headers"],
            forwarded_allow_ips=options["forwarded_allow_ips"],
        )
