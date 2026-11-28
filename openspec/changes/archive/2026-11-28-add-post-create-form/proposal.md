# Proposal

## Why

Posts can only be written in the Django admin, so an author needs a staff account and the admin's interface to publish
anything. The site already has its own login and header, and authors should be able to write and publish a post from
there.

## What Changes

- The header gains a "New post" link, shown only to users who may add posts.
- A new page at `/posts/new/` holds a form with three fields: title, category and body.
- Submitting a valid form publishes the post at once, with the signed-in user as author, and takes the author to the
  post's page with a success message. There are no drafts from this form.
- The post's slug is generated on the server from the title. The author never types it.
- Publishing from the form sets the publication date and queues the subscriber notification and the embedding, in one
  place.
- A new "Authors" group, created by a migration, holds the permissions to add and to view posts.
- `manage.py seed` and the test factories learn about authors, so a seeded site has someone who can use the form.

Out of scope:

- Drafts, editing and deleting posts on the site.
- Tags on the form. Staff add them in the admin.
- Creating categories on the site. They are created in the admin.
- The admin's two publish paths, which stay as they are. Their gaps (the "Publish" action queues no embedding, and
  publishing from the admin edit form sets no publication date) are left for a follow-up change.

## Capabilities

### New Capabilities

- `post-authoring`: who may create posts on the site, the create form and its validation, how the slug is derived, and
  what publishing from the form sets off.

### Modified Capabilities

- `frontend-shell`: the header navigation requirement gains the "New post" link, its visibility rule and its current
  page marking.

## Impact

- `blog`: a new form, view, URL, template, service function and data migration (`0005`), plus an author factory.
- `config/templates/base.html`: the new navigation link.
- `frontend/app.css`: styles for the textarea and a wider form.
- `core/management/commands/seed.py` and `README.md`: seeded authors and the Authors group.
- URLs: `/posts/new/` is taken by the form, so `new` can no longer be a post's slug on the site.
- Celery: each post created from the form queues `notify_subscribers` and `embed_post`, as publishing in the admin does.
- No new dependencies and no schema change.
