from datetime import datetime

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Manual Inspire for test purpose"

    def add_arguments(self, parser) -> None:
        # positional, optional because of nargs="?"
        parser.add_argument(
            "id", type=int, nargs="?", default=30, help="ID (default: 30)"
        )

    def handle(self, *args, **options) -> None:

        try:
            now: datetime = datetime.now()

            self.stdout.write(f"Manual Inspire for test purpose. ID: {options['id']}")
            self.stdout.write(
                self.style.WARNING(f"šodien ir: {now.strftime('%Y-%m-%d %H:%M:%S')}")
            )
            self.stdout.write(self.style.SUCCESS("By, by!"))

        except Exception as e:
            raise CommandError("Up's") from e

        self.stdout.write("Finish!")
