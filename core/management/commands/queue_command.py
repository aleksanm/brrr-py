import argparse

from django.core.management.base import BaseCommand

from core.tasks import run_management_command


class Command(BaseCommand):
    help = "Queue a management command to run on a Celery worker"

    def add_arguments(self, parser):
        parser.add_argument("--queue", default="default")
        parser.add_argument(
            "--delay", type=int, default=0, help="Seconds to wait before running"
        )
        parser.add_argument("name", help="Command to run")
        parser.add_argument("command_args", nargs=argparse.REMAINDER)

    def handle(self, *args, **options):
        result = run_management_command.apply_async(
            args=(options["name"], *options["command_args"]),
            queue=options["queue"],
            countdown=options["delay"],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Queued {options['name']} on '{options['queue']}' (task {result.id})"
            )
        )
