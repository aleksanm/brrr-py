# error-pages Specification

## Purpose

Defines what the site shows when a page is forbidden or not found. It is the site's own page, inside the usual layout,
with a status code that matches and no internal details.

## Requirements

### Requirement: CSRF failures keep their own response

A request rejected by CSRF validation SHALL still respond 403 through the framework's CSRF failure response. It SHALL
NOT render the site's error page.

#### Scenario: Logout without a CSRF token

- **WHEN** a signed-in client posts to `/logout/` without a valid CSRF token
- **THEN** the response is 403 and is not the site's forbidden page

### Requirement: Refused requests show the site's forbidden page

A request refused for lack of permission SHALL respond 403 with the site's error page. The page SHALL render inside
the shared layout, with the header. It SHALL say that the visitor does not have access to the page and SHALL link to
`/`. This SHALL apply whatever the debug setting is.

#### Scenario: Forbidden page

- **WHEN** a signed-in user without access requests a forbidden page
- **THEN** the response is 403 HTML that shows the status 403, says the visitor does not have access, and links to `/`
- **AND** the page has the site's header

### Requirement: Unknown pages show the site's not-found page

When debug mode is off, a request for a page that does not exist SHALL respond 404 with the site's error page. That
covers unknown URLs and the views' own 404s, such as an unknown or draft slug or a bad page number. The page SHALL
render inside the shared layout, with the header. It SHALL say the page was not found and SHALL link to `/`.

#### Scenario: Unknown URL

- **WHEN** debug mode is off and a client requests `/no-such-page/`
- **THEN** the response is 404 HTML that shows the status 404, says the page was not found, and links to `/`

#### Scenario: View raises not found

- **WHEN** debug mode is off and a reader requests `/posts/?page=abc`
- **THEN** the response is 404 and shows the site's not-found page

### Requirement: Error pages show no internal details

Error pages SHALL show only the status code, a fixed message for that status, and the shared layout. They SHALL NOT
include the exception message, the requested path, permission or group names, or other server details.

#### Scenario: No exception details on the page

- **WHEN** a 403 or 404 error page is rendered for a request whose exception carries a message
- **THEN** the response body contains neither that message nor the requested path
