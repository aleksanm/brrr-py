# frontend-shell Specification

## Purpose

Defines how the public site renders pages: every URL returns a complete server-rendered HTML document in one shared
layout, whose header holds the site name, the navigation, the theme control and the sign-in state.

## Requirements

### Requirement: Welcome page shows site name and published post count

The home page SHALL display the site name and the number of published posts. Draft posts SHALL NOT be counted.

#### Scenario: Count excludes drafts

- **WHEN** the database holds 3 published posts and 2 draft posts and `/` is requested
- **THEN** the page shows a published post count of 3

#### Scenario: Empty site

- **WHEN** no posts are published and `/` is requested
- **THEN** the page renders and shows a published post count of 0

### Requirement: Pages are complete server-rendered HTML documents

Every public page SHALL be returned as a complete HTML document that already contains the page's content and that
loads the site's stylesheet and script. Reading content, following navigation, logging in and logging out SHALL work
with JavaScript disabled. Links between pages SHALL be ordinary navigations.

#### Scenario: Browser opens the home page

- **WHEN** a client sends `GET /`
- **THEN** the response is 200 with an HTML content type
- **AND** the document contains the welcome content in its HTML and references the site's stylesheet and script

#### Scenario: Content does not depend on scripts

- **WHEN** a client that runs no JavaScript requests any public page
- **THEN** the page's content, navigation links and forms are present in the response

### Requirement: Header shows the site name and navigation

Every page, the login and error pages included, SHALL show a header with the site name, linking to `/`, and a "Home"
link (`/`). It SHALL show a "Posts" link (`/posts/`) only when the user may view posts, and a "New post" link
(`/posts/new/`) only when the user may add posts. It SHALL mark the current section's link as the current page: on the
create page that is "New post", and not "Posts". The links SHALL be reachable on narrow screens without opening a menu.

#### Scenario: Navigation for a reader

- **WHEN** a user allowed to view posts views `/posts/` or a post page
- **THEN** the header shows "Home" linking to `/` and "Posts" linking to `/posts/`, with "Posts" marked as the current
  page link (`aria-current="page"`)

#### Scenario: Home is current on the home page

- **WHEN** a user allowed to view posts views `/`
- **THEN** "Home" is marked as the current page link, and "Posts" is not

#### Scenario: Posts hidden from anonymous visitors

- **WHEN** an anonymous visitor views `/`
- **THEN** the header shows "Home" and no "Posts" link

#### Scenario: Posts hidden from users without the permission

- **WHEN** a signed-in user who may not view posts views `/`
- **THEN** the header shows "Home" and no "Posts" link

#### Scenario: Navigation for an author

- **WHEN** a user allowed to view and to add posts views `/`
- **THEN** the header shows "Home", "Posts" and "New post", with "New post" linking to `/posts/new/`

#### Scenario: New post is current on the create page

- **WHEN** that user views `/posts/new/`
- **THEN** "New post" is marked as the current page link, and "Home" and "Posts" are not

#### Scenario: New post hidden from readers and anonymous visitors

- **WHEN** an anonymous visitor, or a signed-in user who may view posts but not add them, views any page
- **THEN** the header shows no "New post" link

#### Scenario: New post without Posts

- **WHEN** a signed-in user who may add posts but not view them views `/`
- **THEN** the header shows "Home" and "New post", and no "Posts" link

#### Scenario: Narrow screen

- **WHEN** a visitor views any page on a narrow screen
- **THEN** the site name and the navigation links are visible without opening a menu, and the page does not scroll
  sideways

#### Scenario: Narrow screen for an author

- **WHEN** a user allowed to view and to add posts views any page on a narrow screen
- **THEN** "Home", "Posts" and "New post" are all visible without opening a menu, and the page does not scroll sideways

### Requirement: Header shows the sign-in state

For an anonymous visitor the header SHALL show a "Log in" link to `/login/`. For a signed-in user it SHALL show the
username and a "Log out" button that submits a CSRF-protected POST to `/logout/`.

#### Scenario: Anonymous header

- **WHEN** an anonymous visitor views any page
- **THEN** the header shows "Log in" linking to `/login/`, and no "Log out" button

#### Scenario: Signed-in header

- **WHEN** a signed-in user with username `alice` views any page
- **THEN** the header shows `alice` and a "Log out" button, and no "Log in" link

#### Scenario: Logging out from the header

- **WHEN** a signed-in user activates "Log out"
- **THEN** a POST is sent to `/logout/`, the user lands on `/`, and the header shows "Log in"

### Requirement: Header holds the theme control

The header SHALL hold the color theme control, with the accessible name "Theme", on every page and for anonymous and
signed-in visitors alike. It SHALL be visible on narrow screens without opening a menu.

#### Scenario: Theme control on every page

- **WHEN** any visitor views any page, the login page included
- **THEN** the header contains a control with the accessible name "Theme" that offers Light, Dark and System

#### Scenario: Theme control on a narrow screen

- **WHEN** a visitor on a narrow screen views any page
- **THEN** the control named "Theme" is visible

### Requirement: Pages show messages from the server

When a page is delivered with messages from the server, each message SHALL be shown in the page, styled by its level
(success, info, warning, error) and announced to assistive technology. A message SHALL be shown above the page's
content, unless the server marked it as a toast. A message SHALL be shown on one page load only.

#### Scenario: Message after a redirect

- **WHEN** an action stores a success message and redirects, and the client loads the target page
- **THEN** that page shows the message text, marked as a success message

#### Scenario: Message is not repeated

- **WHEN** the client loads the same page again
- **THEN** the message is not shown

#### Scenario: Ordinary message stays above the content

- **WHEN** a page is delivered with a message that is not marked as a toast, such as the logout confirmation
- **THEN** the message is shown above the page's content, in the flow of the page, and stays for as long as the page
  is open

### Requirement: Toast messages float over the page

A message the server marked as a toast SHALL be shown floating at the bottom of the window, over the page. It SHALL
NOT move the page's content and SHALL NOT cover the header. It SHALL keep the styling of its level and SHALL be
announced to assistive technology like any other message. On a narrow screen it SHALL fit the window's width without
making the page scroll sideways.

#### Scenario: Toast does not move the content

- **WHEN** a page is delivered with a toast message
- **THEN** the message is visible at the bottom of the window, and the page's content starts where it starts on the
  same page without a message

#### Scenario: Toast keeps its level and is announced

- **WHEN** a page is delivered with a success message marked as a toast
- **THEN** the message is styled as a success message and sits in the region that is announced to assistive
  technology

#### Scenario: Toast on a narrow screen

- **WHEN** a page with a toast message is viewed on a narrow screen
- **THEN** the whole message is inside the window, and the page does not scroll sideways

#### Scenario: Toast and an ordinary message together

- **WHEN** a page is delivered with one toast message and one ordinary message
- **THEN** the ordinary message is shown above the content and the toast floats at the bottom of the window

### Requirement: Toast messages disappear by themselves

A toast message SHALL stay visible for about five seconds after the page is shown and SHALL then disappear without
any action from the user, also when JavaScript is disabled. It SHALL stay visible for as long as the pointer rests on
it. For a user who asked the system to reduce motion, it SHALL disappear at once at the end of that time, without
fading.

#### Scenario: Toast leaves after its time

- **WHEN** a page with a toast message has been open for longer than about five seconds
- **THEN** the message is no longer visible, and the rest of the page is unchanged

#### Scenario: Toast without JavaScript

- **WHEN** a client that runs no JavaScript loads a page with a toast message
- **THEN** the message is shown, and disappears after the same time

#### Scenario: Pointer keeps the toast

- **WHEN** the pointer rests on a toast message
- **THEN** the message stays visible until the pointer leaves it

#### Scenario: Reduced motion

- **WHEN** a user whose system asks for reduced motion loads a page with a toast message
- **THEN** the message is shown for the same time and then disappears without a fade

### Requirement: Frontend formatting and build are part of the green check

The project check SHALL fail when the frontend sources are not formatted to the project's style, or when the frontend
does not build for production.

#### Scenario: Unformatted source blocks the check

- **WHEN** a frontend script or stylesheet is not formatted to the project's style
- **THEN** `./scripts/check.sh` exits non-zero

#### Scenario: Broken build blocks the check

- **WHEN** the frontend entry point imports a file that does not exist
- **THEN** `./scripts/check.sh` exits non-zero
