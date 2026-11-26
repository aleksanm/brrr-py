App
  - Django 6.1: the web framework (blog, admin).
  - PostgreSQL with pgvector, unaccent and pg_trgm: the database. pgvector stores post embeddings for semantic search, unaccent ignores accents in full-text search, and pg_trgm helps with fuzzy matching.
  - psycopg 3: the Postgres driver.
  - pgvector (Python): the Django field and queries for vectors.
  - Voyage AI (voyageai): creates the embeddings for semantic search and Ask.
  - Anthropic (anthropic): Claude writes the answers for "ask your posts".
  - Celery with Redis: runs slow work in the background (embedding posts, backfills, queue_command), and Beat runs scheduled jobs.
  - Flower: a web dashboard for watching Celery.
  - django-environ: reads settings from .env.
  - gunicorn: the production web server.
  - WhiteNoise: serves static files (the Vite build and admin assets) in production, since gunicorn doesn't.

  Frontend
  - Django templates: every public page, in <app>/templates/; config/templates/base.html is the shared layout with the header.
  - Vanilla JS and hand-written CSS: frontend/app.js, theme.js and app.css. No framework and no CSS library.
  - Vite+ (vite-plus): Vite's dev server with hot reload and the production build, plus the formatter (vp fmt); django-vite puts its tags into the Django template.
  - Bun: the package manager and script runner (bun install, bun run). No Node needed.

  Development
  - uv: installs dependencies and runs every tool (uv run).
  - ruff: linter.
  - vp fmt (Oxfmt): frontend formatter; the check fails on unformatted JS or CSS. No JS linter or type checker.
  - pyrefly, with django-stubs and celery-types: type checking. The stubs let it understand Django and Celery.
  - pytest and pytest-django: tests.
  - factory-boy: fake data for tests and for manage.py seed.
  - django-debug-toolbar: shows the SQL queries and timings behind each page in dev.

  Agent setup
  - Claude Code reading CLAUDE.md: the project rules the agent follows.
  - django-ai-boost (MCP server): lets the agent look at models, the DB schema, URLs, data and logs, read-only.
  - Vinta Django plugins: expert guidance for Django, Celery and safe migrations, plus a code reviewer.
  - Stop hook and pre-commit hook: both run scripts/check.sh (ruff, pyrefly, manage.py check, pytest, vp fmt --check, vite build). The Stop hook makes the agent fix failures before it finishes, and the pre-commit hook blocks failing commits.