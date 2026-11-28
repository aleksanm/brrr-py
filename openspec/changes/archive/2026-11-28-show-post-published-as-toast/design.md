# Design

## Context

See `proposal.md` for the motivation. The facts in the code that shape the approach:

- `config/templates/base.html` prints every message as `<p class="message {{ message.level_tag }}">` inside
  `<div class="messages" role="status">`, which is the first thing in `<main>`.
- `post_create` in `blog/views.py` adds the message with `messages.success(request, gettext("Post published."))` and
  redirects. The message travels in the session and is printed by whichever page loads next.
- Django's messages take `extra_tags`. `message.tags` is the extra tags followed by the level tag, and equals
  `message.level_tag` for a message without extra tags.
- The header wraps on narrow screens (`.site-header` in `frontend/app.css`), so its height is not fixed.
- The stylesheet has no media queries, no animation and no `z-index` yet. Colors come from tokens that switch with
  the theme.
- Tests assert the message markup as exact strings: `PUBLISHED_MESSAGE` in `blog/tests.py`, `LOGGED_OUT` in
  `accounts/tests.py`, and `<p class="message success">` in `core/tests.py`.
- The only script on the site is the theme control. Content and forms must work without JavaScript (`frontend-shell`).

## Goals / Non-Goals

**Goals:**

- The toast is a property of a message, set where the message is created, so the view decides and the layout only
  renders.
- Messages that are not toasts render byte for byte as they do today.
- No script.

**Non-Goals:**

- A general notification system: queues, stacking, actions or dismissal.
- Removing the toast from the document after it leaves. It stays in the HTML, hidden.

## Decisions

### 1. The view marks the message with `extra_tags="toast"`

`post_create` calls `messages.success(request, gettext("Post published."), extra_tags="toast")`.

- Why not decide in the template from the URL or the message text: the template would have to know which messages
  exist. A tag keeps that knowledge with the code that creates the message.
- Why not a separate context variable or session key: the message already survives the redirect and is shown once.
  A second channel would repeat that machinery.

### 2. The layout prints `message.tags`

`base.html` changes `{{ message.level_tag }}` to `{{ message.tags }}`. The toast renders as
`<p class="message toast success">`, and a message without extra tags renders exactly as before, so the logout and
other tests need no change.

- The toast stays inside the existing `role="status"` container, which keeps the announcement to assistive
  technology and needs no second live region.
- Consequence: any extra tag a future message carries becomes a CSS class. That is the framework's intended use.

### 3. Position: fixed at the bottom of the window

`.message.toast` is `position: fixed` at the bottom right, 1rem from the edges, with a maximum width of about 24rem,
a shadow and a `z-index` above the page. Below a width of 30rem it stretches from the left edge to the right edge
(1rem margins). Its own bottom margin is removed.

- Why the bottom and not the top right, as first sketched: the header's height changes when it wraps, so a fixed
  offset from the top would cover either the header's controls or the post's title on some widths. The bottom of the
  window is free on every page.
- Why `fixed` and not `absolute` inside `<main>`: the confirmation should be seen wherever the page is scrolled to,
  and `fixed` keeps it out of the document's size, so it cannot cause sideways scrolling.
- An empty `.messages` container has no height, so on a page whose only message is a toast the content starts where
  it does without a message.

### 4. Leaving: a CSS animation, no script

```
0s             5s         5.5s
|---------------|----------|
 visible         fading     hidden (opacity 0, visibility hidden)
```

One `@keyframes` rule fades `opacity` to 0 and ends with `visibility: hidden`. The toast runs it with a 5s delay, a
0.5s duration and `animation-fill-mode: forwards`, so the end state holds.

- `.message.toast:hover` sets `animation-play-state: paused`, which keeps the toast while the pointer is on it.
  Keyboard focus cannot pause it: a paragraph is not focusable, and making it focusable would add a tab stop for a
  message that needs no action.
- Inside `@media (prefers-reduced-motion: reduce)` the animation uses `steps(1, end)`, so the toast disappears at
  once at 5.5s with no fade.
- Alternative, a script with `setTimeout` that removes the element: gives a clean document afterwards and could
  pause on focus, but it is the first script a message would depend on, and a visitor without scripts would get a
  toast that never leaves.
- Alternative, no timed exit: decided against in exploration.

### 5. Testing the timing without waiting

Browser tests read the toast's computed `animation-delay` and `animation-duration` to check the five seconds, then
call `document.getAnimations()` and `finish()` on them and assert the toast is hidden. This avoids a six second
sleep and does not depend on the machine's speed. The reduced motion case uses Playwright's
`emulate_media(reduced_motion="reduce")` and checks the computed timing function.

Placement is checked with bounding boxes: the toast's box is inside the viewport at the bottom, and the page's `h1`
has the same vertical position with and without the toast.

## Risks / Trade-offs

- [The page loads in a background tab and the toast is gone before the author looks] → Accepted. The new post on
  screen is the confirmation; the toast only repeats it.
- [The toast stays in the HTML after it leaves] → It is hidden with `visibility: hidden`, so it is neither seen nor
  read again. Tests check visibility, not presence.
- [A screen reader user gets no second chance to hear it] → It is announced once on load like every message today,
  and the page title and heading state the result.
- [A very long toast text on a narrow screen covers the bottom of the page for five seconds] → Only "Post
  published." uses it. Longer messages should stay ordinary messages.
- [Two toasts on one page would overlap] → Out of scope; nothing creates two.
- [Hover does not exist on touch screens] → The toast simply leaves after its time there.
