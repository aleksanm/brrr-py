# Working on mysite with Claude Code

This repo is set up for agentic coding with [Claude Code](https://docs.claude.com/en/docs/claude-code).
Everything described here ships in the repo (`CLAUDE.md`, `.claude/settings.json`, `.mcp.json`,
`.githooks/`, `scripts/`), so a fresh clone gets the same agent setup.

## First session

1. Do the normal [Setup](../README.md#setup) (`uv sync`, `.env`, `migrate`).
2. Activate the shared git hook, if `git config --get core.hooksPath` doesn't print `.githooks`:
   ```bash
   git config core.hooksPath .githooks
   ```
3. Fill the database with fake data (also creates an `admin`/`admin` superuser):
   ```bash
   uv run python manage.py seed
   ```
4. Run `claude` in the repo root. On first start it asks you to:
   - trust the `django-ai-plugins` marketplace and install its four plugins (from `.claude/settings.json`);
   - approve the `django` MCP server (from `.mcp.json`).

   Accept both. Check with `/mcp` (server `django` connected) and `/plugin` (plugins enabled).

## How a task flows

1. **You prompt.** Describe the change in plain words; you don't need to repeat project rules.
2. **Claude reads `CLAUDE.md`.** It is loaded into every session and holds the rules the agent must follow:
   run tools through `uv run`, what "done" means, type-checking and test conventions. Edit it when a rule
   changes; keep it short, it costs context in every session.
3. **Claude looks things up through the MCP server** (models, schema, URLs, settings, rows, logs) instead of
   grepping or writing throwaway scripts, and **loads a Django skill** when the task matches one
   (migrations, Celery, general Django).
4. **Claude edits code and runs `./scripts/check.sh`:** ruff, pyrefly, `manage.py check`, pytest.
5. **The Stop hook runs the same checks** when Claude tries to finish. If they fail, Claude is sent back
   with the output to fix them.
6. **You commit.** The pre-commit hook runs `check.sh` once more and blocks the commit on failure.

## Recipes

### Add or change a model

> Add a `reading_time` field to Post, computed from the body on save.

The `django-safe-migration` skill writes the migration so it doesn't lock tables in production
(`db_default`, concurrent indexes, split migrations). After any migration change, rebuild the reused
test database once:

```bash
uv run pytest --create-db
```

### Add a Celery task

> Send a weekly email digest of new posts via a Celery beat task.

The `django-celery-expert` skill covers retries, idempotency and beat schedules. Run a worker
(see [README](../README.md#setup)) to try it for real.

### Investigate data or a bug

> Ask returns "no relevant posts" for questions about Celery. Find out why.

Claude uses the `django` MCP tools (`query_model`, `database_schema`, `read_recent_logs`, …) to read the
running project and `logs/django.log`. For a known starting point, reseed first:

```bash
uv run python manage.py seed --fresh --seed 42
```

`seed` leaves embeddings empty; run `embed_posts` if the bug involves semantic search or Ask.

### Review before commit

> Review my uncommitted changes with the django-reviewer agent.

The `django-reviewer` agent checks recent changes for clarity and Django conventions. It reviews; it is
not a substitute for the checks.

## Tools reference

| Tool | What it does | When it runs | Configured in | Skip / disable |
| ---- | ------------ | ------------ | ------------- | -------------- |
| `CLAUDE.md` | Project rules for the agent | Loaded into every session | `CLAUDE.md` | Edit the file |
| `check.sh` | ruff, pyrefly, `manage.py check`, pytest | By Claude, by hooks, by hand | `scripts/check.sh` | — |
| Stop hook | Runs `check.sh`, sends failures back to Claude | Each time Claude finishes a turn with Python changes | `.claude/settings.json`, `scripts/claude-stop-check.sh` | Remove the `Stop` entry, or `/hooks` |
| Pre-commit hook | Runs `check.sh`, blocks failing commits | `git commit` | `.githooks/pre-commit` | `git commit --no-verify` |
| `django` MCP server | Read-only access to models, schema, URLs, settings, data, logs (django-ai-boost) | When Claude calls its tools | `.mcp.json` | `/mcp` → disable |
| `django-expert` | Skill: models, views, ORM, auth, tests | Claude loads it when relevant | `.claude/settings.json` | `/plugin` |
| `django-celery-expert` | Skill: Celery tasks, retries, beat | Claude loads it when relevant | `.claude/settings.json` | `/plugin` |
| `django-safe-migration` | Skill: zero-downtime Postgres migrations | Claude loads it when relevant | `.claude/settings.json` | `/plugin` |
| `django-reviewer` | Agent: reviews recent Django changes | When asked, or proactively after changes | `.claude/settings.json` | `/plugin` |
| Factories + `seed` | Fake data for tests and local dev | Tests; `manage.py seed` | `<app>/factories.py`, [README](../README.md#commands) | — |

## What the safety nets don't catch

- **The Stop hook gives Claude one retry.** If checks still fail on the second stop in a row, Claude is
  allowed to finish anyway. "Claude stopped" does not mean "checks are green"; read its final message.
- **The Stop hook only runs on Python changes** (`.py`, `pyproject.toml`, `uv.lock`). Template, CSS or
  `.env` changes skip the checks.
- **The pre-commit hook is off until `core.hooksPath` is set**, and `--no-verify` bypasses it.
- **The MCP server is read-only but sees your real local database.** Don't point a session at a database
  with data you wouldn't paste into a chat.
- **Checks are only as good as the tests.** Green means no lint, type or test failures, not that the
  feature works; try it in the browser or a command.

Personal plugins you install yourself (`/plugin`) work here too, but aren't part of the shared setup.
