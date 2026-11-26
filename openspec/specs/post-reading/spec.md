# post-reading Specification

## Purpose

Lets users allowed to view posts (see `post-access`) read the blog's published posts: a paginated list of them, and a
page for each one. Drafts stay private.

## Requirements

### Requirement: Posts list shows published posts newest first

`/posts/` SHALL list published posts, newest publication date first. Each entry SHALL show the post's title, its
category name and its publication date, and the title SHALL link to `/posts/<slug>/`. Draft posts SHALL NOT be listed.

#### Scenario: Published posts in order

- **WHEN** a visitor views `/posts/` and three posts were published on different dates
- **THEN** all three are listed, the most recently published first, each with its title, category and date

#### Scenario: Drafts are not listed

- **WHEN** a visitor views `/posts/` and the site has one published post and one draft
- **THEN** only the published post is listed

#### Scenario: Title opens the post

- **WHEN** a visitor activates a post title in the list
- **THEN** that post's page at `/posts/<slug>/` is shown

#### Scenario: No published posts

- **WHEN** a visitor views `/posts/` and there are no published posts
- **THEN** the page responds 200 and says there are no posts yet

### Requirement: Posts list is paginated

The posts list SHALL show at most 10 posts per page. The page is chosen with the `page` query parameter, which defaults
to 1. A `page` value that is not a positive integer, or that is past the last page, SHALL respond 404. Every page except
the last SHALL link to the next one, and every page except the first SHALL link to the previous one.

#### Scenario: Second page

- **WHEN** there are 12 published posts and a visitor views `/posts/?page=2`
- **THEN** the 11th and 12th newest posts are listed, with a link to the previous page and none to a next page

#### Scenario: First page links onward

- **WHEN** there are 12 published posts and a visitor views `/posts/`
- **THEN** the 10 newest posts are listed, with a link to `?page=2` and none to a previous page

#### Scenario: Out-of-range or malformed page

- **WHEN** a visitor requests `/posts/?page=3` with 12 published posts, or `/posts/?page=abc`, or `/posts/?page=0`
- **THEN** the response is 404

#### Scenario: Empty site has one page

- **WHEN** there are no published posts and a visitor views `/posts/`
- **THEN** the response is 200 with no previous or next page links

### Requirement: Post page shows a published post

`/posts/<slug>/` SHALL show the published post with that slug: its title, category name, publication date and body. It
SHALL respond 404 for a slug that belongs to a draft or to no post. The page SHALL offer a link back to `/posts/`. Who
may open the page at all is defined by `post-access`, and the 404 rules here apply to users allowed to view posts.

#### Scenario: Viewing a published post

- **WHEN** a user allowed to view posts views `/posts/<slug>/` for a published post
- **THEN** the page shows its title as the main heading, its category, its publication date and its body

#### Scenario: Draft is not public

- **WHEN** any user allowed to view posts, staff and superusers included, requests `/posts/<slug>/` for a draft post
- **THEN** the response is 404

#### Scenario: Unknown slug

- **WHEN** a user allowed to view posts requests `/posts/no-such-post/`
- **THEN** the response is 404

### Requirement: Post body is shown as plain-text paragraphs

The post body SHALL be shown as text, never interpreted as HTML. Each non-blank line of the body SHALL be its own
paragraph, and blank lines SHALL NOT produce empty paragraphs.

#### Scenario: Lines become paragraphs

- **WHEN** a post's body is "First line\n\nSecond line\nThird line"
- **THEN** the page shows three paragraphs: "First line", "Second line" and "Third line"

#### Scenario: Markup is shown literally

- **WHEN** a post's body contains `<script>alert(1)</script><b>bold</b>`
- **THEN** the page shows that text literally, no script runs, and no bold element is created
