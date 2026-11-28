# Tasks

Tests are built with the factories and run with `uv run pytest`. Browser tests are marked `e2e` and run with
`uv run pytest -m e2e` after `bun run build`.

## 1. Toast messages in the layout

- [x] 1.1 In `config/templates/base.html`, print `message.tags` in place of `message.level_tag` (design decision 2).
      Verify with a test in `core/tests.py`, next to `test_message_is_shown_once_after_a_redirect`, that uses an extra
      URL whose view adds a success message with `extra_tags="toast"`: the page has
      `<p class="message toast success">` inside the `role="status"` container, and the existing message tests in
      `core/tests.py` and `accounts/tests.py` pass unchanged
- [x] 1.2 Style `.message.toast` in `frontend/app.css` (design decision 3): fixed at the bottom right, a maximum
      width, a shadow, above the page, full width under 30rem, colors from the tokens. Verify with
      `bun run test:lint` and `bun run build`
- [x] 1.3 Add the timed exit (design decision 4): the keyframes, the 5s delay and 0.5s fade held at the end, the
      pause on hover, and the reduced motion variant. Verify with `bun run test:lint` and `bun run build`
- [x] 1.4 Add browser tests in `core/tests.py` with a URL set like `FlashUrls`, whose page carries one toast and one
      ordinary message: the toast is inside the viewport at its bottom and the ordinary message is above the `h1`;
      the `h1` is at the same height as on the page without messages; at 320px wide the toast is inside the window
      and the page does not scroll sideways; the computed delay is 5s and the duration 0.5s; after `finish()` on the
      page's animations the toast is hidden and the ordinary message still visible; with reduced motion emulated the
      timing function is a step. Verify the tests pass (design decision 5)
- [x] 1.5 Add a browser test that the toast shows with JavaScript blocked (`page.route("**/*.js", ...)` as in
      `test_saved_theme_applies_before_the_frontend_script_runs`) and has the same animation. Verify it passes
- [x] 1.6 Update the messages paragraph in `README.md` ("Layout and navigation"): a message added with
      `extra_tags="toast"` floats at the bottom of the window and leaves after about five seconds, with no script.
      Verify the paragraph matches the behavior the tests in 1.4 assert

## 2. "Post published." as a toast

- [x] 2.1 In `post_create` (`blog/views.py`), add the message with `extra_tags="toast"` (design decision 1). Verify
      by updating `PUBLISHED_MESSAGE` in `blog/tests.py` to the toast markup, so
      `test_valid_submission_publishes_and_lands_on_the_post` and
      `test_author_without_view_post_lands_on_the_home_page` pass: one toast on the landing page, none on reload
- [x] 2.2 Extend `test_author_publishes_a_post_from_the_header_link` in `blog/tests.py`: after publishing, "Post
      published." is visible, fixed at the bottom of the viewport, the post's `h1` is the first thing in `main`
      (nothing above it takes space), and after `finish()` on the animations the message is hidden while the post
      stays. Verify the test passes
- [x] 2.3 Look at the landing page after publishing in the light and dark themes and at 320px wide (screenshots
      from a throwaway browser test are enough). Verify the toast is readable in both themes and covers neither the
      header nor the post's title

## 3. Integration check

- [x] 3.1 Run `openspec validate show-post-published-as-toast --strict` and verify it passes
- [x] 3.2 Run `uv run pytest -m e2e` and verify every browser test passes, the logout message test included
- [x] 3.3 Run `./scripts/check.sh` and verify it ends with "All checks passed."
