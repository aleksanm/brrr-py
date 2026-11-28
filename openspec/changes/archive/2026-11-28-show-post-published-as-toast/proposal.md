# Proposal

## Why

After publishing, the author lands on the new post with "Post published." printed as a static box above the title. It
pushes the post down and stays until the author leaves the page, although the post on screen already confirms what
happened. A short confirmation that floats and then goes away fits this moment better.

## What Changes

- The layout learns a second way to show a server message: a toast. A toast floats over the page at the bottom of the
  window, does not move the page's content, and disappears by itself after about five seconds.
- "Post published." is shown as a toast, on whichever page the author lands on (the post page, or the home page for
  an author who may not view posts).
- Every other message, the logout confirmation included, stays the static box above the content.
- The toast needs no JavaScript. Without scripts it appears and disappears the same way.

Out of scope:

- A close button, or any way to dismiss a toast by hand.
- Turning other messages into toasts, or a toast for error messages.
- Stacking rules for several toasts at once. Only one toast message exists today.
- The subscriber notification job, which is unrelated to this on-page confirmation.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `frontend-shell`: the requirement on messages from the server no longer puts every message above the content, and
  new requirements say how a toast message is placed and when it leaves.
- `post-authoring`: the confirmation after publishing is shown as a toast.

## Impact

- `blog/views.py`: `post_create` marks its success message as a toast.
- `config/templates/base.html`: the message loop prints a message's extra tags as well as its level.
- `frontend/app.css`: the toast's position, look and timed exit.
- `blog/tests.py` and `core/tests.py`: the tests that assert the message's markup, and new browser tests for the toast.
- `README.md`: the paragraph on messages.
- No new dependencies, no script, no migration and no change to what is stored.
