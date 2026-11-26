# post-access Specification

## Purpose

Decides who may read the blog's posts. Staff grant access in the admin with Django's built-in permission to view
posts, held directly or through a group, and everyone else is sent to log in or refused.

## Requirements

### Requirement: Posts pages require the permission to view posts

The posts list (`/posts/`) and every post page (`/posts/<slug>/`) SHALL be served only to a signed-in, active user who
holds the `blog.view_post` permission, whether directly, through a group, or by being a superuser. Holding the
permission SHALL NOT require staff status.

#### Scenario: Permission through a group

- **WHEN** a signed-in user who is not staff and belongs to a group holding `blog.view_post` requests `/posts/`
- **THEN** the response is 200 and shows the posts list

#### Scenario: Permission granted directly

- **WHEN** a signed-in user holding `blog.view_post` as a user permission requests the page of a published post
- **THEN** the response is 200 and shows the post

#### Scenario: Superuser

- **WHEN** a signed-in superuser with no groups or user permissions requests `/posts/`
- **THEN** the response is 200

### Requirement: Signed-in users without the permission are refused

A signed-in user who does not hold `blog.view_post` SHALL get a 403 response for the posts list and for every post
page, whether or not the slug exists. The response SHALL NOT contain any post data, and it SHALL NOT redirect to the
login page.

#### Scenario: Plain user opens the posts list

- **WHEN** a signed-in user with no groups and no permissions requests `/posts/`
- **THEN** the response is 403 and shows the site's forbidden page

#### Scenario: Plain user opens a post

- **WHEN** that user requests `/posts/<slug>/` for a published post, or for a slug that does not exist
- **THEN** the response is 403 in both cases

#### Scenario: Staff without the permission

- **WHEN** a signed-in staff user who does not hold `blog.view_post` requests `/posts/`
- **THEN** the response is 403

### Requirement: The Readers group grants access to posts

After the migrations have run, a group named "Readers" SHALL exist and hold exactly the `blog.view_post` permission.
Adding a user to it SHALL let them read posts from their next request, and removing them SHALL stop them from their
next request. Running the migrations again SHALL NOT duplicate the group or change permissions staff have added to it.

#### Scenario: Group exists after migrating

- **WHEN** the migrations have been applied to an empty database
- **THEN** a group "Readers" exists whose only permission is `blog.view_post`

#### Scenario: Joining and leaving the group

- **WHEN** a signed-in user without the permission is added to "Readers" and requests `/posts/`
- **THEN** the response is 200
- **AND WHEN** they are removed from "Readers" and request `/posts/` again
- **THEN** the response is 403

### Requirement: Anonymous visitors are redirected to the login page

An anonymous request for the posts list or a post page SHALL redirect to the login page. The redirect SHALL carry the
requested path, query string included, in a `next` parameter. The response SHALL NOT contain any post data.

#### Scenario: Anonymous visitor opens the posts list

- **WHEN** an anonymous client requests `/posts/?page=2`
- **THEN** the response redirects to `/login/?next=` followed by the URL-encoded `/posts/?page=2`

#### Scenario: Anonymous visitor opens a post

- **WHEN** an anonymous client requests `/posts/hello/`
- **THEN** the response redirects to `/login/?next=%2Fposts%2Fhello%2F`

#### Scenario: Unknown slug does not reveal itself

- **WHEN** an anonymous client requests `/posts/no-such-post/`
- **THEN** the response redirects to log in, the same as for a post that exists
