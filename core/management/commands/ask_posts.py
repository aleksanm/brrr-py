import anthropic
from django.core.management.base import BaseCommand, CommandError

from blog.ask import Answer, ask


class Command(BaseCommand):
    help = "Ask Claude a question answered from the published, embedded posts"

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "question", nargs="+", help="The question (quotes optional)"
        )

    def handle(self, *args, **options) -> None:
        try:
            answer: Answer = ask(" ".join(options["question"]))
        except anthropic.APIError as e:
            raise CommandError(f"Anthropic API error: {e}")
        self.stdout.write(answer.text)
        if answer.posts:
            self.stdout.write("\nSources:")
            for p in answer.posts:
                # distance comes from .annotate() in semantic_search; type checkers can't see it
                distance = p.distance  # type: ignore
                self.stdout.write(f"  #{p.pk} {p.title} (distance {distance:.3f})")
