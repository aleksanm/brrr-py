from django.core.management.base import BaseCommand

from blog.models import Post
from blog.tasks import embed_missing_posts


class Command(BaseCommand):
    help = "Backfill embeddings for posts that don't have one yet"

    def add_arguments(self, parser) -> None:
        parser.add_argument("--batch-size", type=int, default=64)
        parser.add_argument(
            "--queue",
            action="store_true",
            help="Send to Celery instead of running inline",
        )

    def handle(self, *args, **options) -> None:
        missing = Post.objects.filter(embedding__isnull=True).count()
        if options["queue"]:
            embed_missing_posts.delay(options["batch_size"])
            self.stdout.write(
                self.style.SUCCESS(f"Queued backfill for {missing} posts")
            )
            return
        embed_missing_posts(options["batch_size"])
        left = Post.objects.filter(embedding__isnull=True).count()
        self.stdout.write(
            self.style.SUCCESS(f"Embedded {missing - left} posts, {left} still missing")
        )
