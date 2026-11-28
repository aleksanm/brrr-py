# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
