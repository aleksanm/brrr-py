import factory.random
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from blog.factories import (
    AuthorFactory,
    CategoryFactory,
    PostFactory,
    ReaderFactory,
    TagFactory,
)
from blog.models import Category, Post, Tag


class Command(BaseCommand):
    help = (
        "Fill the database with fake data for development, using the factories in "
        "<app>/factories.py. Ensures an admin/admin superuser. Embeddings are left "
        "empty; run embed_posts afterwards if you need them."
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument("--users", type=int, default=5)
        parser.add_argument(
            "--authors",
            type=int,
            default=1,
            help="Users in the Authors group, who can publish from /posts/new/",
        )
        parser.add_argument("--categories", type=int, default=5)
        parser.add_argument("--tags", type=int, default=15)
        parser.add_argument("--posts", type=int, default=50)
        parser.add_argument(
            "--fresh",
            action="store_true",
            help="Delete posts, tags, categories and non-superusers first",
        )
        parser.add_argument("--seed", type=int, help="Seed for reproducible data")
        parser.add_argument(
            "--force", action="store_true", help="Run even when DEBUG is off"
        )

    def handle(self, *args, **options) -> None:
        if not settings.DEBUG and not options["force"]:
            raise CommandError("DEBUG is off, refusing to seed. Pass --force to run anyway.")
        if options["seed"] is not None:
            factory.random.reseed_random(options["seed"])

        with transaction.atomic():
            if options["fresh"]:
                Post.objects.all().delete()
                Tag.objects.all().delete()
                Category.objects.all().delete()
                User.objects.filter(is_superuser=False).delete()

            if not User.objects.filter(username="admin").exists():
                User.objects.create_superuser("admin", "admin@example.com", "admin")

            # readers, so a seeded site's posts can be read after logging in
            ReaderFactory.create_batch(options["users"])
            # authors, so someone other than the superuser can use the create form
            AuthorFactory.create_batch(options["authors"])
            CategoryFactory.create_batch(options["categories"])
            TagFactory.create_batch(options["tags"])

            # draw from everything in the db, so re-runs without --fresh mix old and new
            users = list(User.objects.order_by("pk"))
            categories = list(Category.objects.order_by("pk"))
            tags = list(Tag.objects.order_by("pk"))
            if options["posts"] and not categories:
                raise CommandError("Posts need a category; pass --categories 1 or more.")

            rng = factory.random.randgen
            for _ in range(options["posts"]):
                PostFactory(
                    author=rng.choice(users),
                    category=rng.choice(categories),
                    tags=rng.sample(tags, k=rng.randint(0, min(3, len(tags)))),
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {options['users']} users, {options['authors']} authors, "
                f"{options['categories']} categories, "
                f"{options['tags']} tags, {options['posts']} posts. Log in as admin/admin."
            )
        )
