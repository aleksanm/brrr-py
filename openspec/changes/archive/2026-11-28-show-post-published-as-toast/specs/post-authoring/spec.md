# Spec Delta

## MODIFIED Requirements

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
