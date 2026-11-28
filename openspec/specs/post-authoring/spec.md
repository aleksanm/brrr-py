# post-authoring Specification

## Purpose

Lets authors write and publish a post from the site itself instead of the admin: who may do so, the form they fill in,
how the post's address is derived, and what publishing sets off.

## Requirements

### Requirement: Creating a post requires the permission to add posts

The create page (`/posts/new/`) SHALL be served, and its submissions accepted, only for a signed-in, active user who
holds the `blog.add_post` permission, whether directly, through a group, or by being a superuser. Holding the
permission SHALL NOT require staff status. A signed-in user without it SHALL get a 403 response that does not redirect
to the login page, and a submission from such a user SHALL NOT create a post.

#### Scenario: Author opens the form

- **WHEN** a signed-in user who is not staff and holds `blog.add_post` requests `/posts/new/`
- **THEN** the response is 200 and shows the create form

#### Scenario: Superuser

- **WHEN** a signed-in superuser with no groups or user permissions requests `/posts/new/`
- **THEN** the response is 200

#### Scenario: Reader is refused

- **WHEN** a signed-in user who holds `blog.view_post` but not `blog.add_post` requests `/posts/new/`
- **THEN** the response is 403 and shows the site's forbidden page

#### Scenario: Submission without the permission

- **WHEN** a signed-in user without `blog.add_post` posts valid form data to `/posts/new/`
- **THEN** the response is 403 and no post is created

#### Scenario: Staff without the permission

- **WHEN** a signed-in staff user who does not hold `blog.add_post` requests `/posts/new/`
- **THEN** the response is 403

### Requirement: Anonymous visitors are redirected from the create page

An anonymous request to the create page, whether a GET or a submission, SHALL redirect to the login page with the
requested path in a `next` parameter. A submission SHALL NOT create a post.

#### Scenario: Anonymous visitor opens the form

- **WHEN** an anonymous client requests `/posts/new/`
- **THEN** the response redirects to `/login/?next=/posts/new/`

#### Scenario: Anonymous submission

- **WHEN** an anonymous client posts valid form data to `/posts/new/`
- **THEN** the response redirects to the login page and no post is created

### Requirement: The Authors group grants writing and reading

After the migrations have run, a group named "Authors" SHALL exist and hold exactly the `blog.add_post` and
`blog.view_post` permissions. Adding a user to it SHALL let them create posts from their next request. Running the
migrations again SHALL NOT duplicate the group or change permissions staff have added to it.

#### Scenario: Group exists after migrating

- **WHEN** the migrations have been applied to an empty database
- **THEN** a group "Authors" exists whose permissions are exactly `blog.add_post` and `blog.view_post`

#### Scenario: Joining the group

- **WHEN** a signed-in user without permissions is added to "Authors" and requests `/posts/new/` and then `/posts/`
- **THEN** both responses are 200

#### Scenario: Migration runs again

- **WHEN** the group already exists, staff have added another permission to it, and the group is created again
- **THEN** there is still one "Authors" group and it still holds the permission staff added

### Requirement: The create form asks for title, category and body

The create page SHALL show a form with exactly three inputs: a title, a category chosen from the existing categories,
and a body. Each SHALL have a visible label. The form SHALL NOT ask for a slug, an author, a status, a publication
date or tags. It SHALL be submitted as a CSRF-protected POST and SHALL work with JavaScript disabled.

#### Scenario: Form fields

- **WHEN** an author opens `/posts/new/` and the site has the categories "News" and "Notes"
- **THEN** the page shows inputs labelled "Title", "Category" and "Body", and "Category" offers "News" and "Notes"
- **AND** the page has no input for a slug, an author, a status, a publication date or tags

#### Scenario: Submission without a CSRF token

- **WHEN** an author posts valid form data to `/posts/new/` without a valid CSRF token
- **THEN** the response is 403 and no post is created

### Requirement: A valid submission publishes the post

A valid submission SHALL create one post with the submitted title, category and body. The post SHALL be published,
with the signed-in user as its author, the time of the submission as its publication date, and no tags. It SHALL be
readable at its post page and listed on the posts list from the next request.

#### Scenario: Post is created as published

- **WHEN** author `alice` submits the title "Hello world", the category "News" and the body "First line"
- **THEN** one post exists with that title, category and body, status published, author `alice`, a publication date
  of now, and no tags

#### Scenario: Post is readable at once

- **WHEN** an author has just created a post titled "Hello world"
- **THEN** `/posts/hello-world/` shows it and `/posts/` lists it first

#### Scenario: Submitted author is ignored

- **WHEN** an author's submission also carries `author`, `status`, `slug` or `published_at` values
- **THEN** the post is created as if they had not been sent

### Requirement: The author lands on the new post with a confirmation

After a valid submission the response SHALL redirect, and the page the author lands on SHALL show one success message
saying the post was published. The message SHALL be shown as a toast. An author who may view posts SHALL land on the
new post's page. An author who may not view posts SHALL land on the home page instead.

#### Scenario: Author who may view posts

- **WHEN** an author holding `blog.add_post` and `blog.view_post` submits a valid form with the title "Hello world"
- **THEN** the response redirects to `/posts/hello-world/`
- **AND** that page shows the post and one success message with the text "Post published."

#### Scenario: Author who may not view posts

- **WHEN** a user holding `blog.add_post` but not `blog.view_post` submits a valid form
- **THEN** the post is created and the response redirects to `/`
- **AND** the home page shows one success message with the text "Post published."

#### Scenario: Confirmation is a toast

- **WHEN** an author has just published a post and the landing page is shown
- **THEN** "Post published." floats at the bottom of the window as a toast, the post's title is not pushed down by
  it, and it disappears by itself

#### Scenario: Confirmation is not repeated

- **WHEN** the author loads the landing page again
- **THEN** no "Post published." message is shown

### Requirement: Invalid submissions are shown again with their errors

A submission with a missing or invalid value SHALL NOT create a post. It SHALL show the form again with an error next
to each invalid input and the submitted values kept. A title or body that holds only whitespace SHALL count as missing.
A title longer than 200 characters SHALL be invalid, as SHALL a category that does not exist.

#### Scenario: Empty submission

- **WHEN** an author submits the form with every input empty
- **THEN** the form is shown again with an error for the title, the category and the body, and no post is created

#### Scenario: Values are kept

- **WHEN** an author submits a title and a category but no body
- **THEN** the form is shown again with the submitted title, the chosen category still selected and an error for the
  body

#### Scenario: Whitespace only

- **WHEN** an author submits a body of only spaces and line breaks
- **THEN** the form is shown again with an error for the body, and no post is created

#### Scenario: Title too long

- **WHEN** an author submits a title of 201 characters
- **THEN** the form is shown again with an error for the title, and no post is created

#### Scenario: Unknown category

- **WHEN** an author submits a category value that matches no category
- **THEN** the form is shown again with an error for the category, and no post is created

### Requirement: The create page explains a site without categories

When the site has no categories, the create page SHALL NOT show the form. It SHALL say that a category must be created
before a post can be written. A submission in that state SHALL NOT create a post.

#### Scenario: No categories

- **WHEN** an author opens `/posts/new/` on a site with no categories
- **THEN** the response is 200, shows no form inputs or submit button, and says that a category is needed first

### Requirement: The slug is derived from the title

The new post's slug SHALL be the title in lower case, with accents removed, every run of other characters that are not
ASCII letters, digits, underscores or hyphens turned into one hyphen, and no leading or trailing hyphen. It SHALL be at
most 50 characters. When the title leaves nothing, the slug SHALL be `post`.

#### Scenario: Plain title

- **WHEN** an author creates a post titled "Hello, World!"
- **THEN** its slug is `hello-world`

#### Scenario: Accented title

- **WHEN** an author creates a post titled "Rīgas ziņas"
- **THEN** its slug is `rigas-zinas`

#### Scenario: Long title

- **WHEN** an author creates a post whose title is 200 characters long
- **THEN** its slug is at most 50 characters and does not end with a hyphen

#### Scenario: Nothing left of the title

- **WHEN** an author creates a post titled "!!!" or "Привет"
- **THEN** its slug is `post`

### Requirement: Slugs are unique and never shadow the create page

When the derived slug is already used by another post, draft or published, or is `new`, the post SHALL get the derived
slug followed by `-2`, or by the lowest higher number that is free. The result SHALL stay within 50 characters, with
the derived part shortened to make room. A duplicate title SHALL NOT be an error.

#### Scenario: Same title twice

- **WHEN** a post with the slug `hello` exists and an author creates another post titled "Hello"
- **THEN** the new post's slug is `hello-2`, and a third one's is `hello-3`

#### Scenario: Slug taken by a draft

- **WHEN** a draft with the slug `hello` exists and an author creates a post titled "Hello"
- **THEN** the new post's slug is `hello-2`

#### Scenario: Reserved slug

- **WHEN** an author creates a post titled "New"
- **THEN** its slug is `new-2`, and `/posts/new/` still shows the create form

#### Scenario: Long slug with a suffix

- **WHEN** a post exists whose slug is 50 characters long, and an author creates a post whose title derives the same
  slug
- **THEN** the new post's slug ends with `-2` and is at most 50 characters

### Requirement: Publishing from the form notifies subscribers and queues the embedding

Each post created from the form SHALL have its subscriber notification and its embedding queued once, and only after
the post has been saved. A submission that creates no post SHALL queue neither.

#### Scenario: Valid submission

- **WHEN** an author's valid submission has been saved
- **THEN** one subscriber notification and one embedding job are queued for the new post

#### Scenario: Invalid submission

- **WHEN** an author submits the form with an empty body
- **THEN** no notification and no embedding job are queued
