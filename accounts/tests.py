import json
import re

import pytest
from django.test import Client
from playwright.sync_api import ConsoleMessage, Page, Request, expect

from accounts.factories import UserFactory
from blog.factories import PostFactory, ReaderFactory

pytestmark = pytest.mark.django_db

PASSWORD = "password"  # UserFactory's default


@pytest.fixture
def user():
    return UserFactory(username="alice")


def post_login(client, username, password, url="/login/"):
    return client.post(url, {"username": username, "password": password})


def home(client):
    return client.get("/").content.decode()


def signed_in_username(client):
    match = re.search(r'<span class="username">(.*?)</span>', home(client))
    return match.group(1) if match else None


GENERAL_ERROR = re.compile(r'<div role="alert" class="message error">(.*?)</div>', re.DOTALL)
FIELD_ERROR = '<p class="field-error">'


def username_input(html):
    match = re.search(r'<input type="text" name="username"[^>]*>', html)
    assert match, "no username field"
    return match.group(0)


def test_anonymous_visitor_gets_login_page(client):
    response = client.get("/login/")
    html = response.content.decode()

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    form = html[html.index('<form method="post" class="form">') :]
    assert 'name="csrfmiddlewaretoken"' in form
    assert "value=" not in username_input(form)
    assert '<input type="password" name="password"' in form
    assert not GENERAL_ERROR.search(html)
    assert FIELD_ERROR not in html


def test_signed_in_user_is_redirected_away_from_login(client, user):
    client.force_login(user)

    response = client.get("/login/")

    assert response.status_code == 302
    assert response["Location"] == "/"


def test_valid_form_post_signs_in(client, user):
    response = post_login(client, "alice", PASSWORD)

    assert response.status_code == 302
    assert response["Location"] == "/"
    assert signed_in_username(client) == "alice"


def test_form_login_with_csrf_signs_in(user):
    client = Client(enforce_csrf_checks=True)
    html = client.get("/login/").content.decode()
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html)
    assert token

    response = client.post(
        "/login/",
        {
            "username": "alice",
            "password": PASSWORD,
            "csrfmiddlewaretoken": token.group(1),
        },
    )

    assert response.status_code == 302
    assert signed_in_username(client) == "alice"


def test_login_rotates_session_key(client, user):
    session = client.session
    session["seen"] = True
    session.save()
    before = client.cookies["sessionid"].value

    post_login(client, "alice", PASSWORD)

    assert client.cookies["sessionid"].value != before


@pytest.mark.parametrize(
    "target", ["https://evil.example/", "//evil.example/", "javascript:alert(1)"]
)
def test_next_parameter_is_ignored(client, user, target):
    response = post_login(client, "alice", PASSWORD, f"/login/?next={target}")

    assert response["Location"] == "/"


def test_same_site_next_is_followed(client, user):
    response = post_login(client, "alice", PASSWORD, "/login/?next=/posts/hello/")

    assert response["Location"] == "/posts/hello/"


def test_login_form_posts_to_the_url_it_was_opened_at(client):
    html = client.get("/login/?next=/posts/").content.decode()

    # no action attribute: the browser posts to the current URL, query string included
    assert '<form method="post" class="form">' in html


def test_failed_login_keeps_next(client, user):
    url = "/login/?next=/posts/hello/"

    failed = post_login(client, "alice", "wrong", url)
    assert failed.status_code == 200
    assert '<form method="post" class="form">' in failed.content.decode()

    assert post_login(client, "alice", PASSWORD, url)["Location"] == "/posts/hello/"


def test_wrong_password_and_unknown_user_get_the_same_error(client, user):
    wrong = post_login(client, "alice", "nope-secret").content.decode()
    unknown = post_login(client, "nobody", "nope-secret").content.decode()

    wrong_error = GENERAL_ERROR.search(wrong)
    unknown_error = GENERAL_ERROR.search(unknown)
    assert wrong_error and unknown_error
    assert wrong_error.group(1).strip()
    assert wrong_error.group(1) == unknown_error.group(1)
    assert FIELD_ERROR not in wrong
    assert 'value="alice"' in username_input(wrong)
    assert "nope-secret" not in wrong
    assert signed_in_username(client) is None


def test_inactive_user_cannot_sign_in(client):
    UserFactory(username="bob", is_active=False)

    html = post_login(client, "bob", PASSWORD).content.decode()

    assert GENERAL_ERROR.search(html)
    assert signed_in_username(client) is None


def test_missing_fields_get_field_errors(client):
    html = post_login(client, "", "").content.decode()

    assert html.count(FIELD_ERROR) == 2
    assert not GENERAL_ERROR.search(html)
    assert signed_in_username(client) is None


def test_json_body_is_a_submission_with_missing_fields(client, user):
    response = client.post(
        "/login/",
        json.dumps({"username": "alice", "password": PASSWORD}),
        content_type="application/json",
    )

    assert response.status_code == 200
    assert response.content.decode().count(FIELD_ERROR) == 2
    assert signed_in_username(client) is None


def test_logout_ends_session(client, user):
    client.force_login(user)

    response = client.post("/logout/")

    assert response.status_code == 302
    assert response["Location"] == "/"
    assert signed_in_username(client) is None


def test_anonymous_logout_redirects_home(client):
    response = client.post("/logout/")

    assert response["Location"] == "/"


LOGGED_OUT = '<p class="message success">You have been logged out.</p>'


def test_logout_reports_success(client, user):
    client.force_login(user)
    client.post("/logout/")

    html = home(client)

    assert html.count(LOGGED_OUT) == 1
    assert html.count('class="message ') == 1


def test_anonymous_logout_carries_no_message(client):
    client.post("/logout/")

    assert 'class="message ' not in home(client)


def test_logout_message_is_delivered_once(client, user):
    client.force_login(user)
    client.post("/logout/")
    assert LOGGED_OUT in home(client)

    assert 'class="message ' not in home(client)


def test_get_logout_is_refused(client, user):
    client.force_login(user)

    response = client.get("/logout/")

    assert response.status_code == 405
    assert signed_in_username(client) == "alice"


def test_logout_without_csrf_token_is_refused(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)

    response = client.post("/logout/")

    assert response.status_code == 403
    assert signed_in_username(client) == "alice"


def signed_in_as(page: Page, username: str):
    # the header shows the username next to the Log out button
    return page.locator("header").get_by_text(username)


def log_out_button(page: Page):
    return page.locator("header").get_by_role("button", name="Log out")


@pytest.mark.e2e
@pytest.mark.django_db(transaction=True)  # live_server runs in another thread
def test_login_and_logout_in_the_browser(
    orm_in_playwright_loop, live_server, built_bundle, page: Page
):
    UserFactory(username="alice")
    console_errors: list[str] = []

    def on_console(msg: ConsoleMessage) -> None:
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("console", on_console)
    page.on("pageerror", lambda exc: console_errors.append(str(exc)))

    page.goto(f"{live_server.url}/")
    expect(page.get_by_role("link", name="Log in")).to_be_visible()

    page.get_by_role("link", name="Log in").click()
    expect(page).to_have_url(f"{live_server.url}/login/")

    page.get_by_label("Username").fill("alice")
    page.get_by_label("Password").fill("wrong")
    page.get_by_role("button", name="Log in").click()
    expect(page.get_by_role("alert")).to_be_visible()
    expect(page.get_by_label("Username")).to_have_value("alice")
    expect(page.get_by_label("Password")).to_have_value("")

    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page).to_have_url(f"{live_server.url}/")
    expect(signed_in_as(page, "alice")).to_be_visible()
    expect(page.get_by_role("link", name="Log in")).to_have_count(0)

    page.goto(f"{live_server.url}/login/")
    expect(page).to_have_url(f"{live_server.url}/")

    # straight after login: the CSRF token rotated, the page's form must carry the new one
    log_out_button(page).click()
    expect(page.get_by_role("link", name="Log in")).to_be_visible()

    assert console_errors == []


@pytest.mark.e2e
@pytest.mark.django_db(transaction=True)
def test_login_in_the_browser_lands_on_next(
    orm_in_playwright_loop, live_server, built_bundle, page: Page
):
    ReaderFactory(username="alice")
    PostFactory.create_batch(11, published=True)

    page.goto(f"{live_server.url}/login/?next=/posts/%3Fpage%3D2")
    page.get_by_label("Username").fill("alice")
    page.get_by_label("Password").fill("wrong")
    page.get_by_role("button", name="Log in").click()
    expect(page.get_by_role("alert")).to_be_visible()

    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page).to_have_url(f"{live_server.url}/posts/?page=2")


@pytest.mark.e2e
@pytest.mark.django_db(transaction=True)
def test_log_out_button_logs_out_with_a_message(
    orm_in_playwright_loop, live_server, built_bundle, page: Page
):
    UserFactory(username="alice")
    logout_requests: list[str] = []
    console_errors: list[str] = []

    def on_request(request: Request) -> None:
        if request.url.endswith("/logout/"):
            logout_requests.append(request.method)

    def on_console(msg: ConsoleMessage) -> None:
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("request", on_request)
    page.on("console", on_console)
    page.on("pageerror", lambda exc: console_errors.append(str(exc)))

    page.goto(f"{live_server.url}/login/")
    page.get_by_label("Username").fill("alice")
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(signed_in_as(page, "alice")).to_be_visible()
    assert logout_requests == []

    log_out_button(page).click()

    expect(page).to_have_url(f"{live_server.url}/")
    expect(page.get_by_role("link", name="Log in")).to_be_visible()
    expect(log_out_button(page)).to_have_count(0)
    message = page.get_by_role("status").get_by_text("You have been logged out.")
    expect(message).to_be_visible()
    assert logout_requests == ["POST"]

    page.reload()
    expect(page.get_by_role("status").get_by_text("You have been logged out.")).to_have_count(0)
    assert console_errors == []
