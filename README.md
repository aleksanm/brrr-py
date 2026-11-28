# mysite

Django blog with Postgres full-text search, semantic search (pgvector + Voyage
embeddings) and "ask your posts" answered by Claude. Public pages are Django
templates with a little vanilla JS and hand-written CSS, bundled by Vite.

## Setup

```bash
uv sync
bun install                           # Bun 1.4.4+; frontend toolchain
git config core.hooksPath .githooks   # run checks before each commit
cp .env.example .env        # then fill in the values
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
bun run dev                           # second terminal: Vite dev server with HMR
```

Open http://localhost:8000/. With `DEBUG=True`, pages load their scripts from the
Vite dev server on port 5173, so keep `bun run dev` running.

The frontend toolchain needs only [Bun](https://bun.sh). Vite+ (`vp`) is installed into
`node_modules` and run through `bun run`; nothing is installed globally. Node is not
required: with no `node` on `PATH`, Bun runs `vp` itself (checked with `bun run build`).

`./scripts/dev.sh` starts both servers in one terminal (Ctrl-C stops both).

### Running in Polyscope

`polyscope.json` runs `uv sync` and `bun install` when a workspace is created, and starts
`./scripts/dev.sh` for the preview pane at http://localhost:8000.
The ports are fixed, so only one workspace can run the app at a time.

Staff and authors sign in at `/login/`; the header on every page shows Log in or Log out.
There is no sign-up: create accounts in the admin (`/admin/`). Logout is a POST to `/logout/`.

Two groups, made by migrations, say what an account may do on the site. Add users to them in
the admin:

| Group | Permissions | Lets a user |
| ----- | ----------- | ----------- |
| Readers | `blog.view_post` | read the posts at `/posts/` |
| Authors | `blog.add_post`, `blog.view_post` | also publish a post from `/posts/new/` |

Neither needs staff status.

`.env`:

| Variable            | Purpose                                             |
| ------------------- | --------------------------------------------------- |
| `DATABASE_URL`      | Postgres connection string                          |
| `VOYAGE_API_KEY`    | Embeddings (Voyage `voyage-4`, 1024 dims)           |
| `ANTHROPIC_API_KEY` | Answers (`claude-sonnet-5`)                         |
| `CELERY_BROKER_URL` | Redis, default `redis://127.0.0.1:6379/0`           |
| `CELERY_RESULT_BACKEND` | Redis, default `redis://127.0.0.1:6379/1`       |
| `DJANGO_VITE_DEV_MODE` | Load assets from the Vite dev server (HMR); default `DEBUG` |

Working with Claude Code? See [docs/agentic-workflow.md](docs/agentic-workflow.md) for the agent setup and workflow.

`.env` is read at startup. After changing it, restart `runserver` and the Celery worker.

Migrations enable the `unaccent`, `pg_trgm` and `vector` (pgvector) Postgres
extensions and create the `simple_unaccent` search configuration. The database
user needs permission to create extensions, or a superuser must create them first.

Celery (needed only for the `--queue` options and the admin backfill buttons):

```bash
uv run celery -A config worker -l info
uv run celery -A config beat -l info
```

## How search and Ask work

- Publishing a post in the admin, or from the form at `/posts/new/`, queues
  `embed_post`, which stores a Voyage embedding in `Post.embedding`.
- Full-text search: `blog.search.search_posts`. Semantic search:
  `blog.search.semantic_search`.
- Ask: the question is embedded, the 5 nearest **published** posts are sent to
  Claude, and it answers only from them, citing `[#id]`.
- Posts without an embedding are invisible to semantic search and Ask.

## Admin

Posts list (`/admin/blog/post/`):

- **Embedded** column and **embedding** filter (Missing / Present) show which
  posts still need an embedding.
- **Backfill embeddings** button queues a backfill of every post missing one.
- **Backfill embeddings for selected posts** action does the same for a selection.
- **Ask Claude** button opens `/admin/blog/post/ask/`.

Posts published with the "Publish selected posts" action are not embedded
automatically. Backfill them afterwards.

## Frontend

Every page is a Django template; nothing is rendered in the browser. A view ends in
`render(request, "<app>/<page>.html", {...})`, and the template extends the layout and
fills its `content` block:

| Page | View | Template |
| ---- | ---- | -------- |
| layout | - | `config/templates/base.html` |
| welcome `/` | `core.views.welcome` | `core/templates/core/welcome.html` |
| login `/login/` | `accounts.views.login_view` | `accounts/templates/accounts/login.html` |
| posts list `/posts/` | `blog.views.post_list` | `blog/templates/blog/post_list.html` |
| new post `/posts/new/` | `blog.views.post_create` | `blog/templates/blog/post_form.html` |
| post `/posts/<slug>/` | `blog.views.post_detail` | `blog/templates/blog/post_detail.html` |
| 403, 404 | Django's default handlers | `config/templates/403.html`, `404.html` |

To add a page: write the view, add its URL, and create a template that starts with
`{% extends "base.html" %}`. Templates get `user`, `perms` and `messages` from Django's
context processors and `site_name` from `core/context_processors.py`.

The frontend sources are three files, built by [Vite+](https://viteplus.dev) into
`frontend/dist/`:

| File | What it holds |
| ---- | ------------- |
| `frontend/app.js` | The script entry point: starts the theme control |
| `frontend/theme.js` | The color theme logic |
| `frontend/app.css` | The stylesheet entry point: color tokens, base element styles, layout, forms, buttons, messages |

`base.html` loads both through django-vite: a `<link rel="stylesheet">` and a module
script. Pages are styled with JavaScript off, and the stylesheet is a plain link in
development too (served by the Vite dev server, still hot-reloaded), so pages don't
flash unstyled.

| Command | What it does |
| ------- | ------------ |
| `bun run dev` | Vite dev server: hot reload for CSS and JS, and a page reload when a template under any `templates/` directory changes |
| `bun run lint` | Format `frontend/` and `vite.config.js` in place (`vp fmt`) |
| `bun run test:lint` | Check the formatting without changing files (`vp fmt --check`) |
| `bun run build` | The production build into `frontend/dist/` |

With `DEBUG=True` Django reads templates fresh on every request (the `loaders` option in
`config/settings.py`), so that reload always shows the saved template.

`scripts/check.sh` runs `test:lint` and `build` too, so unformatted frontend code or a
broken build fails the hooks. There is no JavaScript linter or type checker. The
formatter's settings (4 spaces, single quotes, 80 columns) are the `fmt` block in
`vite.config.js`. Django templates are not formatted.

Style with the color tokens defined in `frontend/app.css` (`var(--background)`,
`var(--muted-foreground)`, `var(--border)`, `var(--destructive)`, ...), not fixed colors.
The tokens switch with the color theme; fixed colors don't.

### Layout and navigation

`config/templates/base.html` is the one layout, used by every page including login and
the error pages. Its header holds the site name, the navigation, the theme control and
the sign-in state: the username and a Log out button (a plain POST form, no
confirmation), or a Log in link. The header wraps on narrow screens; there is no menu to
open. Add a navigation link in the `<nav aria-label="Site">` element there; the current
section is marked with `aria-current="page"` from the URL name. "Posts" shows only to
users who hold `blog.view_post`, and "New post" only to users who hold `blog.add_post`.

Messages from `django.contrib.messages` are printed above the page content, styled by
level, on the next page load. A message added with `extra_tags="toast"` (as "Post
published." is) floats at the bottom of the window instead, without moving the content,
and leaves after about five seconds. That is a CSS animation, so it needs no script; it
waits while the pointer rests on the toast and skips the fade under reduced motion.

The public post pages are `/posts/` (published posts, 10 per page, `?page=n`) and
`/posts/<slug>/` (`blog/views.py`). Drafts 404 there for everyone; preview them in the
admin. A post's body is plain text: each line is a paragraph, and HTML in it is shown
as text. Dates are printed in the server's language and time zone.

`/posts/new/` is the create form: title, category and body. A valid submission publishes
the post at once, with the signed-in user as author, through `blog.services.create_post`,
which also queues the subscriber notification and the embedding. The slug is made from the
title (`hello`, then `hello-2` when taken); `new` is reserved for the form's own address.
Categories and tags are still managed in the admin, and there are no drafts or editing on
the site.

### Color theme

The header's Theme select offers Light, Dark and System, and System (the OS setting) is
the default. The choice is stored per browser in `localStorage["theme"]`; nothing goes
to the server. `frontend/theme.js` owns the logic and puts the `dark` class on `<html>`.
A small inline script in `config/templates/base.html` does the same before first paint,
so pages don't flash the wrong theme. It repeats the storage key and the rule, so keep
it in step with `theme.js`.

Browser tests are pytest tests marked `e2e`. They drive a headless Chromium against
`live_server` and the built bundle. They're opt-in, and `check.sh` doesn't run them:

```bash
uv run playwright install chromium   # once; downloads to ~/.cache/ms-playwright
bun run build                        # the tests use frontend/dist, not the Vite dev server
uv run pytest -m e2e
```

## Deploying

gunicorn doesn't serve static files; WhiteNoise serves `/static/` from inside Django.

```bash
bun install --frozen-lockfile && bun run build
uv run python manage.py collectstatic --noinput
uv run python manage.py check --deploy    # warns if the Vite manifest is missing
# then restart gunicorn
```

Keep `frontend/dist/.vite/manifest.json` on the server: django-vite reads it at
startup, and without it pages render with no stylesheet or script.

## Commands

All live in `core/management/commands/`. Run with `uv run python manage.py <command>`.

| Command | What it does |
| ------- | ------------ |
| `embed_posts [--batch-size N] [--queue]` | Backfill embeddings for posts that have none. Inline by default, `--queue` sends it to Celery. |
| `ask_posts <question>` | Ask Claude about the posts. Prints the answer and source posts. Quotes are optional. |
| `export_posts [path]` | Write all posts to a JSON file (default `posts.json`). |
| `import_posts [path] [--author USER]` | Load posts from that file (default `posts.json`). |
| `seed [--users N] [--authors N] [--categories N] [--tags N] [--posts N] [--fresh] [--seed N] [--force]` | Fill the database with fake data from the factories and ensure an `admin`/`admin` superuser. `--users` are readers; `--authors` (default 1) are in the Authors group and can publish from `/posts/new/`; all have the password `password`. `--fresh` deletes posts, tags, categories and non-superusers first; `--seed` makes the data reproducible. Refuses to run with `DEBUG` off unless `--force`. Leaves embeddings empty. |
| `queue_command <name> [args]` | Run any management command on a Celery worker (`--queue`, `--delay`). |

### Backfill

```bash
uv run python manage.py embed_posts
```

### Ask

```bash
uv run python manage.py ask_posts how do I reduce api cost
```

## Moving posts to a new server

Migrations create the tables but not the content, so move the posts with a file.

```bash
# old server
uv run python manage.py export_posts posts.json

# new server
uv run python manage.py migrate
uv run python manage.py createsuperuser      # if there's no user yet
uv run python manage.py import_posts posts.json
uv run python manage.py embed_posts          # regenerate embeddings
```

The file holds each post's slug, title, body, status, dates, author username,
category and tags. It does not hold embeddings (tied to the Voyage model, so
regenerate them) or the search vector (Postgres computes it).

Import behavior:

- Posts are matched by slug, so re-running updates instead of duplicating.
- Categories and tags are created if missing.
- If a post's author username doesn't exist on the new server, the first
  superuser is used, or the user given by `--author`.
- The whole import is one transaction: a bad file imports nothing.
- Original `created_at` is kept.
- A re-imported post whose body changed keeps its old embedding until it is
  cleared or re-embedded (admin action **Backfill embeddings for selected posts**).
