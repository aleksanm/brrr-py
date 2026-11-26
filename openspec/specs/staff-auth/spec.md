# staff-auth Specification

## Purpose

Lets staff and authors, whose accounts are created in the admin, sign in to and out of the site through its own login
page instead of the admin's.

## Requirements

### Requirement: Login page is served to anonymous visitors

An anonymous visitor who requests the login page SHALL get it as a site page holding a login form, with an empty
username and no errors. The form SHALL post to the URL the page was opened at, so a `next` parameter is kept.

#### Scenario: Anonymous visitor opens the login page

- **WHEN** an anonymous client sends `GET /login/`
- **THEN** the response is 200 HTML with a login form that has username and password fields
- **AND** the username field is empty and the page shows no errors

### Requirement: Signed-in users skip the login page

A signed-in user who requests the login page SHALL be redirected to the home page instead of seeing the form.

#### Scenario: Signed-in user opens the login page

- **WHEN** a signed-in client sends `GET /login/`
- **THEN** the response redirects to `/`

### Requirement: Invalid credentials are rejected without revealing why

A login with a wrong password, an unknown username or an inactive account SHALL NOT start a session. It SHALL render
the login page again with the same single general error, so the response does not reveal whether the username exists.
The submitted username SHALL be kept and the password SHALL NOT be sent back.

#### Scenario: Wrong password

- **WHEN** a client posts an existing username with a wrong password to `/login/`
- **THEN** the response is the login page with a general error and the submitted username in the username field
- **AND** the client is still anonymous
- **AND** the response does not contain the submitted password

#### Scenario: Unknown username gets the same error

- **WHEN** a client posts a username that does not exist
- **THEN** the response is the login page with the same general error as for a wrong password

#### Scenario: Inactive account

- **WHEN** a client posts the correct credentials of an inactive user
- **THEN** the client is still anonymous and the login page shows an error

#### Scenario: Missing fields

- **WHEN** a client posts an empty username or password
- **THEN** the response is the login page with an error for each missing field and the client is still anonymous

### Requirement: Logout ends the session

A logout request SHALL end the authenticated session and redirect to the home page. A logout by an anonymous client
SHALL also redirect to the home page.

#### Scenario: Signed-in user logs out

- **WHEN** a signed-in client posts to `/logout/` with a valid CSRF token
- **THEN** the response redirects to `/`
- **AND** a following request is anonymous

#### Scenario: Anonymous logout

- **WHEN** an anonymous client posts to `/logout/` with a valid CSRF token
- **THEN** the response redirects to `/`

### Requirement: Logout only through a CSRF-protected POST

Logout SHALL only be accepted as a POST with a valid CSRF token, so that a link or image on another site cannot sign
the user out.

#### Scenario: GET logout is refused

- **WHEN** a signed-in client sends `GET /logout/`
- **THEN** the response is 405
- **AND** the client is still signed in

#### Scenario: POST without CSRF token is refused

- **WHEN** a signed-in client posts to `/logout/` without a valid CSRF token
- **THEN** the response is 403
- **AND** the client is still signed in

### Requirement: Logout reports success

When a logout ends a signed-in session, the page the client lands on SHALL show exactly one success-level message
saying the user has been logged out. A logout by an anonymous client SHALL NOT produce a message. The message SHALL be
delivered once: later page requests SHALL NOT show it again.

#### Scenario: Signed-in user logs out

- **WHEN** a signed-in client posts to `/logout/` with a valid CSRF token and follows the redirect to `/`
- **THEN** the page for `/` shows one success message with the text "You have been logged out."

#### Scenario: Anonymous logout carries no message

- **WHEN** an anonymous client posts to `/logout/` and follows the redirect to `/`
- **THEN** the page for `/` shows no messages

#### Scenario: Message is delivered once

- **WHEN** a client that has just received the logout message requests `/` again
- **THEN** that page shows no messages

### Requirement: Correct credentials start a session

A login submitted with the correct username and password of an active account SHALL start an authenticated session.
The session identifier SHALL change on login. The response SHALL redirect to the `next` target when it is a path on
this site, and to the home page otherwise. Off-site, scheme-relative and other unsafe `next` values SHALL be ignored.

#### Scenario: Successful login

- **WHEN** a client posts the correct username and password of an active user to `/login/`
- **THEN** the response redirects to `/`
- **AND** a following request to `/` is authenticated as that user

#### Scenario: Session is rotated

- **WHEN** a client with an existing session logs in successfully
- **THEN** the session cookie value after login differs from the one before

#### Scenario: Same-site next is followed

- **WHEN** a successful login is posted to `/login/?next=/posts/hello/`
- **THEN** the response redirects to `/posts/hello/`

#### Scenario: next survives the login page in the browser

- **WHEN** a visitor opens `/login/?next=/posts/?page=2`, submits valid credentials from the form, and is redirected
- **THEN** they land on `/posts/?page=2`

#### Scenario: next survives a failed attempt

- **WHEN** a visitor on `/login/?next=/posts/hello/` first submits a wrong password and then the correct one
- **THEN** after the second submit they land on `/posts/hello/`

#### Scenario: next parameter is ignored

- **WHEN** a successful login is posted to `/login/?next=https://evil.example/` or `/login/?next=//evil.example/`
- **THEN** the response redirects to `/`
