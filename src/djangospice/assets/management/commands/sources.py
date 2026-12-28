from django.core.management.base import BaseCommand

from djangospice.assets.discovery.tailwind import write_tailwind_sources


class Command(BaseCommand):
    help = "Discover and generate Tailwind CSS sources."

    def handle(self, *args, **options):
        output = write_tailwind_sources()

        self.stdout.write(
            self.style.SUCCESS(
                f"Tailwind sources generated: {output}"
            )
        )
