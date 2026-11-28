# Spec Delta

## MODIFIED Requirements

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
