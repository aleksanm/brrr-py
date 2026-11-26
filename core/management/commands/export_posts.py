import json

from django.core.management.base import BaseCommand

from blog.models import Post


class Command(BaseCommand):
    help = "Export posts (with category, tags, author) to a JSON file. Embeddings are not exported"

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default="posts.json")

    def handle(self, *args, **options):
        posts = (
            Post.objects.defer("embedding")
            .select_related("author", "category")
            .prefetch_related("tags")
            .order_by("pk")
        )
        data = [
            {
                "slug": p.slug,
                "title": p.title,
                "body": p.body,
                "status": p.status,
                "author": p.author.get_username(),
                "category": {"name": p.category.name, "slug": p.category.slug},
                "tags": sorted(t.name for t in p.tags.all()),
                "published_at": p.published_at.isoformat() if p.published_at else None,
                "created_at": p.created_at.isoformat(),
            }
            for p in posts
        ]
        with open(options["path"], "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.stdout.write(
            self.style.SUCCESS(f"Exported {len(data)} posts to {options['path']}")
        )
