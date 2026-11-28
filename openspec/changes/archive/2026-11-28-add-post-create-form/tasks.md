# Tasks

Tests go in `blog/tests.py` unless a task names another file, and are built with the factories. Run them with
`uv run pytest`.

## 1. Authors group

- [x] 1.1 Add `blog/migrations/0005_authors_group.py`, modelled on `0004`: create the group "Authors" with
      `blog.add_post` and `blog.view_post`, `get_or_create` plus `permissions.add()`, reverse as a no-op. Verify with
      `uv run python manage.py migrate` and then `uv run pytest --create-db` once
- [x] 1.2 Add an `authors` fixture and tests next to the Readers ones: the group holds exactly the two permissions,
      and running the migration function again keeps one group and a permission staff added. Verify the tests pass
- [x] 1.3 Add `AuthorFactory` to `blog/factories.py`, built like `ReaderFactory`, with a test that its user has
      `blog.add_post` and `blog.view_post`. Verify the test passes

## 2. Creating a published post

- [x] 2.1 Add the slug helper and `RESERVED_SLUGS` to `blog/services.py` (design decision 2). Verify with
      parametrized tests for: a plain title, an accented title, a 200 character title, titles that leave nothing,
      a taken slug (`-2`, then `-3`), a slug taken by a draft, the title "New", and a 50 character slug needing a
      suffix
- [x] 2.2 Add `create_post(*, author, title, body, category)` to `blog/services.py` (design decision 1). Verify with a
      test that the post is published, has the author, a publication date of now and no tags
- [x] 2.3 Queue `notify_subscribers` and `embed_post` on commit. Verify with a test that uses
      `django_capture_on_commit_callbacks(execute=True)` and monkeypatched `.delay` attributes: each is called once
      with the new post's id, and neither is called before the commit
- [x] 2.4 Retry on a slug collision at insert. Verify with a test that makes the first chosen slug collide (for
      example by patching the helper to return a taken slug once) and asserts the post is still created with a free
      slug

## 3. Form, view and page

- [x] 3.1 Add `blog/forms.py` with `PostForm` (title, category, body). Verify with tests that empty, whitespace-only,
      201 character title and unknown category data are invalid with an error on the right field
- [x] 3.2 Add `post_create` to `blog/views.py` and route `posts/new/` before the slug route in `blog/urls.py`, with a
      comment on the order. Verify with tests: an author gets 200, a superuser gets 200, a reader and a staff user
      without the permission get 403, an anonymous GET and POST redirect to `/login/?next=/posts/new/`, and a
      POST without the permission creates no post
- [x] 3.3 Add `blog/templates/blog/post_form.html` in the style of `accounts/login.html`, with a "Publish" button and
      the note for a site without categories. Verify with tests that the page has inputs labelled Title, Category and
      Body and no others, lists the categories, and on a site without categories shows the note and no inputs
- [x] 3.4 Handle a valid POST: call `create_post`, add the "Post published." message, redirect to the post page, or
      to `/` for a user without `blog.view_post`. Verify with tests for both redirects, the message on the landing
      page, the post appearing first on `/posts/`, and submitted `author`, `status`, `slug` and `published_at` values
      being ignored
- [x] 3.5 Re-render invalid submissions. Verify with tests that an empty POST shows three field errors and creates no
      post, that a POST without a body keeps the title and the selected category, and that no job is queued
- [x] 3.6 Verify with a test using `Client(enforce_csrf_checks=True)` that a POST without a token is 403 and creates
      no post

## 4. Header link and styles

- [x] 4.1 Add the "New post" link to `config/templates/base.html`, shown with `perms.blog.add_post` and current on
      `post_create`. Verify with tests in `core/tests.py`: an author sees all three links, "New post" is the only
      current link on `/posts/new/`, a reader and an anonymous visitor see no "New post", and a user with only
      `add_post` sees "Home" and "New post"
- [x] 4.2 Style the form in `frontend/app.css` (design decision 6): textarea in the shared input rule, full-width
      select and textarea, textarea height, `.form.wide`. Verify with `bun run test:lint` and `bun run build`, and
      by looking at the form in light and dark theme
- [x] 4.3 Add browser tests (`uv run pytest -m e2e`, after `bun run build`) with `.delay` patched: an author logs in,
      follows "New post", fills the form, publishes, and lands on the post page with the message; and at 320px wide
      the three links are visible and the page does not scroll sideways on `/` and `/posts/new/`. Fix the header
      styles if the second one fails. Verify both tests pass

## 5. Seed data and documentation

- [x] 5.1 Add `--authors N` (default 1) to `core/management/commands/seed.py`, creating them with `AuthorFactory`.
      Verify by extending the seed test in `core/tests.py` to assert a seeded user can add posts
- [x] 5.2 Update `README.md`: the `seed` row gains `--authors`, and the section on accounts or permissions says that
      the Authors group lets a user publish from `/posts/new/`. Verify the documented `seed` command runs as written

## 6. Integration check

- [x] 6.1 Check that no post has the slug `new`: use the `django` MCP server's `query_model` on `blog.Post` filtered by
      `slug="new"`, and report the result. If one exists, stop and tell the user before going on
- [x] 6.2 Run `openspec validate add-post-create-form --strict` and verify it passes
- [x] 6.3 Run `./scripts/check.sh` and verify it ends with "All checks passed."
