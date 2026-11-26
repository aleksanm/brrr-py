import json

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_datetime

from blog.models import Category, Post, Tag


class Command(BaseCommand):
    help = (
        "Import posts from a JSON file made by export_posts. Safe to re-run: "
        "posts are matched by slug and updated. Run embed_posts afterwards."
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument("path", nargs="?", default="posts.json")
        parser.add_argument(
            "--author",
            help="Username to use when a post's author doesn't exist here "
            "(default: first superuser)",
        )

    def handle(self, *args, **options) -> None:
        User = get_user_model()
        try:
            with open(options["path"], encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            raise CommandError(f"Can't read {options['path']}: {e}")

        fallback = self._fallback_author(User, options["author"])
        users = {}

        def author_for(name):
            if name not in users:
                users[name] = self._find_user(User, name) or fallback
            return users[name]

        created = updated = 0
        with transaction.atomic():
            for item in data:
                category, _ = Category.objects.get_or_create(
                    slug=item["category"]["slug"],
                    defaults={"name": item["category"]["name"]},
                )
                post, was_created = Post.objects.update_or_create(
                    slug=item["slug"],
                    defaults={
                        "title": item["title"],
                        "body": item["body"],
                        "status": item["status"],
                        "author": author_for(item["author"]),
                        "category": category,
                        "published_at": parse_datetime(item["published_at"])
                        if item["published_at"]
                        else None,
                    },
                )
                post.tags.set(
                    [Tag.objects.get_or_create(name=n)[0] for n in item["tags"]]
                )
                # created_at is auto_now_add, so restore the original via update()
                Post.objects.filter(pk=post.pk).update(
                    created_at=parse_datetime(item["created_at"])
                )
                created += was_created
                updated += not was_created

        self.stdout.write(
            self.style.SUCCESS(f"Imported: {created} created, {updated} updated")
        )
        self.stdout.write("Next: manage.py embed_posts")

    def _fallback_author(self, User, username):
        if username:
            user = self._find_user(User, username)
        else:
            user = User.objects.filter(is_superuser=True).order_by("pk").first()
        if user is None:
            raise CommandError(
                "No author available - create a superuser or pass --author"
            )
        return user

    def _find_user(self, User, username):
        # get_by_natural_key looks up by User.USERNAME_FIELD
        try:
            return User.objects.get_by_natural_key(username)
        except User.DoesNotExist:
            return None
