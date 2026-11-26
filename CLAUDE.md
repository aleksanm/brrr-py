# mysite

Django blog on Postgres (pgvector, unaccent, pg_trgm) with Celery. Run every tool through `uv run`.

## Done means green

Finish every code change by running `./scripts/check.sh` and getting it green: ruff, pyrefly,
`manage.py check`, pytest, `vp fmt --check`, vite build (the frontend steps run through `bun run`). A Stop hook runs the same script and blocks on failures; the git pre-commit hook does too.

The pre-commit hook lives in `.githooks/` and is active only once `git config --get core.hooksPath` prints
`.githooks`. Before the first commit in a fresh clone, check that and run `git config core.hooksPath .githooks` if needed.

## Inspecting the app

The `django` MCP server (django-ai-boost, configured in `.mcp.json`) gives read-only access to the running project.
For questions about schema, routes, settings or data, use its tools (`list_models`, `database_schema`, `list_urls`,
`get_setting`, `query_model`, `read_recent_logs`) instead of grepping or writing ad-hoc shell scripts.
Logs go to `logs/django.log`.

## Type-checking conventions

pyrefly is the only type checker, in both the editor (PyCharm) and `check.sh`.

- Fields added by `.annotate()` are invisible to pyrefly: read them with a trailing `# type: ignore`
  and a comment naming the annotate call.

## Tests

pytest-style tests in `<app>/tests.py`, with `pytestmark = pytest.mark.django_db` and fixtures (see `blog/tests.py`).
Build test data with the factory_boy factories in `<app>/factories.py`; `manage.py seed` uses the same factories.
The test database is reused between runs (`--reuse-db`); after adding or changing a migration, run
`uv run pytest --create-db` once.
