# Design

## Context

See `proposal.md` for the motivation. The facts in the code that shape the approach:

- `Post` requires `title`, `slug` (unique, 50 characters), `body`, `author` and `category`. `tags` are optional.
- The site's views are function views guarded by `@login_required` and
  `@permission_required(..., raise_exception=True)`, which gives the login redirect for anonymous visitors and a 403
  for signed-in users (`blog/views.py`).
- `blog/urls.py` routes `posts/<slug:slug>/`, which also matches `posts/new/`.
- Pages must work without JavaScript (`frontend-shell`), so nothing on the form can depend on a script.
- The Readers group is made by `blog/migrations/0004_readers_group.py`, which creates the permissions itself because
  `post_migrate` has not run yet on a fresh database.
- `publish_post()` in `blog/services.py` sets `published_at` and queues `notify_subscribers`. The admin's `save_model`
  queues `notify_subscribers` and `embed_post` but sets no date. Neither does all three.
- Tests run with `--reuse-db` and without a Celery broker. Ordinary tests never fire `on_commit` hooks; browser tests
  use real transactions, so they do.

## Goals / Non-Goals

**Goals:**

- One function owns everything that creating a published post involves, so the view stays thin and the rules are
  testable without HTTP.
- The new code follows the patterns already in the project: function views, a hand-written template with `.form` and
  `.field`, a data migration for the group, factory_boy factories for test data.

**Non-Goals:**

- Changing `publish_post()` or `PostAdmin.save_model`. The admin behaves exactly as before.
- A general slug utility for other models. Only posts made by the form need it.
- Protecting against a double submit.

## Decisions

### 1. A `create_post` service owns publishing from the form

`blog/services.py` gains `create_post(*, author, title, body, category) -> Post`. Inside one `transaction.atomic()` it
derives the slug, creates the post with `status=PUBLISHED` and `published_at=timezone.now()`, and registers
`notify_subscribers.delay` and `embed_post.delay` with `transaction.on_commit`.

- Why not put this in the form's `save()` or the view: the admin already shows what happens when publish side effects
  live next to the UI, as its two paths have drifted apart. A service gives the follow-up change one function to route
  the admin through.
- Why not reuse `publish_post()`: it takes an existing draft, saves with `update_fields`, and queues no embedding.
  Creating a draft and then publishing it would mean two writes and a moment where the post is a draft.

### 2. Slug derivation, with a retry for races

A private helper in `blog/services.py` builds the slug:

1. `base = slugify(title)[:50].strip("-_")`, or `"post"` when that is empty. Django's `slugify` without
   `allow_unicode` strips accents and drops other non-ASCII characters, which is the behavior the spec describes.
2. If `base` is not `new` and no post has it, use it.
3. Otherwise try `-2`, `-3`, and so on, trimming `base` to `50 - len(suffix)` and stripping a trailing hyphen again,
   until one is free. One query fetches the existing slugs that start with the trimmed base, so the loop does not query
   per candidate.

Two authors submitting the same title at the same moment can both pick the same free slug. The unique constraint then
rejects the second insert. `create_post` wraps the insert in a savepoint, catches `IntegrityError`, and derives again,
up to three times before letting the error surface.

- Alternative, an editable slug field: rejected during exploration. Without JavaScript the author would type a valid,
  unique slug by hand on every post.
- Alternative, a random suffix: avoids the race but gives uglier addresses for the common case of no collision.
- The reserved words live in one constant, `RESERVED_SLUGS = {"new"}`, next to the helper, with a comment pointing at
  `blog/urls.py`.

### 3. A `ModelForm` with three fields

`blog/forms.py` (new) holds `PostForm(ModelForm)` with `fields = ["title", "category", "body"]`. The model already
gives the rules the spec asks for: required fields, the 200 character title, whitespace stripping, and a category
that must exist. Listing the fields is also what makes submitted `author`, `status`, `slug` or `published_at` values
be ignored. The view does not call `form.save()`; it passes `form.cleaned_data` to `create_post`.

The category select keeps Django's empty first option, so an author has to choose one.

### 4. The view and its URL

`post_create` in `blog/views.py`, decorated with `@require_http_methods(["GET", "POST"])`, `@login_required` and
`@permission_required("blog.add_post", raise_exception=True)`, in the order `post_list` uses.

- `path("posts/new/", post_create, name="post_create")` is declared before the slug route. A comment says why the
  order matters.
- On a valid POST: call `create_post`, add `messages.success(request, gettext("Post published."))`, then redirect to
  `post_detail` when `request.user.has_perm("blog.view_post")`, else to `/`.
- The view passes `has_categories` to the template, which shows either the form or the note. A POST while there are no
  categories fails validation on the category and renders the note.
- Alternative, `/posts/create/` or a URL outside `/posts/`: would avoid reserving a slug, but `/posts/new/` is the
  conventional address and one reserved word is cheap.

### 5. The Authors group is a data migration

`blog/migrations/0005_authors_group.py` mirrors `0004`: create the `blog` permissions if they are missing,
`get_or_create` the group, and `permissions.add()` both permissions, so staff additions survive a re-run. Reversing is
a no-op for the same reason as `0004`. The `create_permissions` workaround is copied, not imported, since a migration
should not depend on another migration's code.

- `blog/factories.py` gains `AuthorFactory`, built like `ReaderFactory`.
- `seed` gains `--authors N` (default 1) and creates them with `AuthorFactory`.
- The group is specified in `post-authoring`, not in `post-access`, whose purpose is who may read.

### 6. Template and styles

- `blog/templates/blog/post_form.html` follows `accounts/login.html`: `.form`, one `.field` per input, errors as
  `.field-error`, a submit button labelled "Publish". Non-field errors are rendered too, for the unlikely case of one.
- `base.html` adds the link inside `{% if perms.blog.add_post %}`, current when `section == "post_create"`. The
  "Posts" link's condition is unchanged, so it is not current on the create page.
- `frontend/app.css`: `textarea` joins the `input, select` rule; `.field select` and `.field textarea` get
  `width: 100%`; the textarea gets a minimum height and vertical resize only; a `.form.wide` modifier lifts the
  22rem cap for this form. The header needs no new rules if the three links already wrap at 320px; the browser test
  in the tasks decides that.

### 7. Testing the queued jobs

Ordinary tests use pytest-django's `django_capture_on_commit_callbacks(execute=True)` with `monkeypatch` on
`notify_subscribers.delay` and `embed_post.delay`, recording the calls. Browser tests patch the same two attributes,
because their real transactions would otherwise try to reach the broker. The project has no mocking library and does
not need one for this.

## Risks / Trade-offs

- [An existing post already has the slug `new`] → Its page becomes unreachable once the form's route is in front. The
  tasks include a check of the data, and such a post is re-slugged in the admin before deploying.
- [Publishing is immediate and notifies subscribers, with no preview] → Accepted in exploration. The permission is the
  gate, and it is given only through the Authors group or by staff.
- [A double click creates two posts, `hello` and `hello-2`] → Accepted for now. Staff can delete the duplicate in the
  admin.
- [The broker is down when the post commits] → `.delay` raises inside the `on_commit` hook, after the post is saved,
  so the author sees an error page although the post exists. This is the admin's behavior today, and this change keeps
  it. The embedding can be recovered with the admin's backfill.
- [The admin still has two publish paths that disagree] → Out of scope by decision. `create_post` is written so a
  follow-up can route both through shared code.
- [A hand-granted `add_post` without `view_post`] → The author lands on the home page with the confirmation instead of
  a 403.

## Migration Plan

1. Before deploying, confirm no post has the slug `new`.
2. Deploy and run `manage.py migrate`, which creates the Authors group. No schema changes.
3. Staff add authors to the group in the admin.

Rollback: deploy the previous version. The group and any posts made through the form stay, and both are harmless
without the form. Reversing `0005` keeps the group on purpose.
