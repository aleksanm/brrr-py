# color-theme Specification

## Purpose

Lets each visitor read the site in a light or dark color theme, or have it follow their operating system's setting,
and keeps that choice across visits in the same browser.

## Requirements

### Requirement: Visitors choose Light, Dark or System

Every page SHALL offer three color theme choices: Light, Dark and System. Light and Dark SHALL show the site in that
theme regardless of the OS setting. System SHALL show the theme that matches the OS's preferred color scheme. Choosing
one SHALL apply it at once, without a page reload or navigation.

#### Scenario: Choosing Dark

- **WHEN** a visitor on a light OS opens the theme control and chooses Dark
- **THEN** the page switches to the dark theme at once, at the same URL, without a full reload

#### Scenario: Choosing Light on a dark OS

- **WHEN** a visitor whose OS prefers dark chooses Light
- **THEN** the page shows the light theme

#### Scenario: The current choice is shown

- **WHEN** a visitor opens the theme control
- **THEN** the control indicates which of Light, Dark or System is in effect

### Requirement: System is the default

A visitor who has never chosen a theme in this browser SHALL get System, so the site follows their OS's preferred
color scheme.

#### Scenario: First visit on a dark OS

- **WHEN** a visitor with no saved choice and an OS that prefers dark opens any page
- **THEN** the page shows the dark theme

#### Scenario: First visit on a light OS

- **WHEN** a visitor with no saved choice and an OS that prefers light opens any page
- **THEN** the page shows the light theme

### Requirement: The choice persists in the browser

A theme choice SHALL be remembered in the visitor's browser and SHALL apply to every later page load and visit in that
browser until the visitor changes it. The choice SHALL NOT be sent to or stored on the server. It SHALL be the same
whether or not the visitor is signed in.

#### Scenario: Choice survives a reload

- **WHEN** a visitor chooses Dark and then reloads the page
- **THEN** the page shows the dark theme and the control shows Dark

#### Scenario: Choice survives sign-in

- **WHEN** a visitor chooses Dark and then logs in
- **THEN** the page after login shows the dark theme

#### Scenario: Unreadable stored value

- **WHEN** the stored choice is missing, unrecognized or cannot be read
- **THEN** the page behaves as System

### Requirement: The theme applies before the first paint

On a full page load, the saved or default theme SHALL be in effect before the page is first painted, so the page never
shows the other theme first.

#### Scenario: No flash of the light theme

- **WHEN** a visitor whose saved choice is Dark opens any page with a full page load
- **THEN** the document is already in the dark theme when its HTML has been parsed, before the frontend script runs

### Requirement: System mode follows OS changes live

While the choice is System, a change to the OS's preferred color scheme SHALL update an open page without a reload.
While the choice is Light or Dark, OS changes SHALL have no effect.

#### Scenario: OS switches to dark in System mode

- **WHEN** the choice is System and the OS preference changes from light to dark while a page is open
- **THEN** the page switches to the dark theme without a reload

#### Scenario: OS change ignored for an explicit choice

- **WHEN** the choice is Light and the OS preference changes to dark
- **THEN** the page stays in the light theme
