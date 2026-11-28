import re

import pytest
from django.contrib import messages
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.http import Http404
from django.shortcuts import redirect
from django.test import Client
from django.urls import include, path
from playwright.sync_api import ConsoleMessage, Page, expect

from accounts.factories import UserFactory
from accounts.models import User
from blog.factories import AuthorFactory, CategoryFactory, PostFactory, ReaderFactory
from blog.models import Category, Post, Tag
from core.views import welcome

pytestmark = pytest.mark.django_db


def seed(**options):
    call_command("seed", users=2, categories=2, tags=3, posts=4, force=True, **options)


def test_seed_creates_data_and_admin():
    seed()
    assert User.objects.filter(username="admin", is_superuser=True).exists()
    # 2 readers (--users) and 1 author (the --authors default)
    assert User.objects.filter(is_superuser=False).count() == 3
    assert User.objects.filter(is_superuser=False, groups__name="Readers").count() == 2
    author = User.objects.get(groups__name="Authors")
    assert author.has_perm("blog.add_post")
    assert author.has_perm("blog.view_post")
    assert not author.is_staff
    assert Category.objects.count() == 2
    assert Tag.objects.count() == 3
    assert Post.objects.count() == 4
    assert not Post.objects.filter(embedding__isnull=False).exists()


def test_seed_fresh_replaces_data_but_keeps_superusers():
    PostFactory.create_batch(3)
    seed(fresh=True, authors=2)
    assert Post.objects.count() == 4
    assert User.objects.filter(is_superuser=False).count() == 4
    assert User.objects.filter(groups__name="Authors").count() == 2


def test_seed_without_authors():
    seed(authors=0)
    assert not User.objects.filter(groups__name="Authors").exists()


def test_seed_refuses_without_debug(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("seed")


def test_published_trait_sets_published_at():
    assert PostFactory(published=True).published_at is not None
    assert PostFactory(draft=True).published_at is None


@pytest.mark.parametrize(
    ("url", "immutable"),
    [
        ("/static/assets/app-3f9a1c2b.js", True),
        ("/static/assets/Welcome-B1x_9aZq.css", True),
        ("/static/admin/css/base.css", False),
        ("/static/admin/js/vendor/jquery/jquery.min.js", False),
    ],
)
def test_only_vite_hashed_assets_are_cached_forever(settings, url, immutable):
    assert settings.WHITENOISE_IMMUTABLE_FILE_TEST("", url) is immutable


@pytest.fixture
def get_html(client):
    """GET a page with the test client and return its HTML."""

    def get(url="/"):
        return client.get(url).content.decode()

    return get


HOME_LINK = '<a href="/">Home</a>'
HOME_LINK_CURRENT = '<a href="/" aria-current="page">Home</a>'
POSTS_LINK = '<a href="/posts/">Posts</a>'
POSTS_LINK_CURRENT = '<a href="/posts/" aria-current="page">Posts</a>'
NEW_POST_LINK = '<a href="/posts/new/">New post</a>'
NEW_POST_LINK_CURRENT = '<a href="/posts/new/" aria-current="page">New post</a>'
LOG_IN_LINK = '<a href="/login/">Log in</a>'
LOG_OUT_FORM = '<form method="post" action="/logout/">'


def test_home_page_is_html_with_content_and_assets(client, settings):
    settings.SITE_NAME = "Test Blog"

    response = client.get("/")
    html = response.content.decode()

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    assert html.lstrip().startswith("<!doctype html>")
    assert "<h1>Test Blog</h1>" in html
    assert (
        '<script type="module" crossorigin="" src="/static/assets/app-3f9a1c2b.js">'
        in html
    )
    assert '<link rel="stylesheet" href="/static/assets/app-9e8d7c6b.css">' in html


def test_page_applies_color_theme_before_frontend_script(get_html):
    html = get_html()

    match = re.search(r"<script>(.*?)</script>", html, re.DOTALL)
    assert match, "no inline theme script"
    assert 'localStorage.getItem("theme")' in match.group(1)
    assert match.start() < html.index('<script type="module"')


def test_site_name_comes_from_the_setting(get_html, settings):
    settings.SITE_NAME = "Test Blog"

    assert '<a class="brand" href="/">Test Blog</a>' in get_html()
    assert '<a class="brand" href="/">Test Blog</a>' in get_html("/login/")


def test_published_count_excludes_drafts(get_html):
    PostFactory.create_batch(3, published=True)
    PostFactory.create_batch(2, draft=True)

    assert "<strong>3</strong> published posts" in get_html()


def test_welcome_renders_on_empty_site(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "<strong>0</strong> published posts" in response.content.decode()


# header


def test_header_for_an_anonymous_visitor(get_html):
    html = get_html()

    assert HOME_LINK_CURRENT in html
    assert 'href="/posts/"' not in html
    assert LOG_IN_LINK in html
    assert LOG_OUT_FORM not in html
    assert "Log out" not in html


def test_header_for_a_reader_on_the_home_page(client, get_html):
    client.force_login(ReaderFactory())

    html = get_html()

    assert HOME_LINK_CURRENT in html
    assert POSTS_LINK in html


def test_header_marks_posts_as_current_on_the_posts_pages(client, get_html):
    client.force_login(ReaderFactory())
    PostFactory(published=True, slug="hello")

    for url in ["/posts/", "/posts/hello/"]:
        html = get_html(url)
        assert POSTS_LINK_CURRENT in html
        assert HOME_LINK in html


def test_header_hides_posts_from_a_user_without_the_permission(client, get_html):
    client.force_login(UserFactory())

    html = get_html()

    assert HOME_LINK_CURRENT in html
    assert 'href="/posts/"' not in html


def test_header_for_an_author_on_the_home_page(client, get_html):
    client.force_login(AuthorFactory())

    html = get_html()

    assert HOME_LINK_CURRENT in html
    assert POSTS_LINK in html
    assert NEW_POST_LINK in html
    assert html.index(HOME_LINK_CURRENT) < html.index(POSTS_LINK) < html.index(NEW_POST_LINK)


@pytest.mark.parametrize("categories", [1, 0])  # the form, and the note shown without categories
def test_header_marks_only_new_post_as_current_on_the_create_page(
    client, get_html, categories
):
    client.force_login(AuthorFactory())
    CategoryFactory.create_batch(categories)

    html = get_html("/posts/new/")

    assert NEW_POST_LINK_CURRENT in html
    assert HOME_LINK in html
    assert POSTS_LINK in html
    assert html.count('aria-current="page"') == 1


@pytest.mark.parametrize("make_user", [None, UserFactory, ReaderFactory])
@pytest.mark.parametrize("url", ["/", "/posts/", "/login/", "/no-such-page/"])
def test_header_hides_new_post_from_users_who_may_not_add_posts(
    client, get_html, make_user, url
):
    if make_user:
        client.force_login(make_user())

    assert "New post" not in get_html(url)


def test_header_shows_new_post_without_posts_to_a_user_with_only_add_post(client, get_html):
    user = UserFactory()
    user.user_permissions.add(
        Permission.objects.get(content_type__app_label="blog", codename="add_post")
    )
    client.force_login(user)

    html = get_html()

    assert HOME_LINK_CURRENT in html
    assert NEW_POST_LINK in html
    assert 'href="/posts/"' not in html


def test_header_shows_the_signed_in_user_and_a_logout_form(client, get_html):
    client.force_login(UserFactory(username="alice"))

    html = get_html()

    assert '<span class="username">alice</span>' in html
    logout_form = html[html.index(LOG_OUT_FORM) : html.index("</form>")]
    assert 'name="csrfmiddlewaretoken"' in logout_form
    assert re.search(r'<button type="submit"[^>]*>Log out</button>', logout_form)
    assert LOG_IN_LINK not in html


@pytest.mark.parametrize("url", ["/", "/login/", "/no-such-page/"])
@pytest.mark.parametrize("signed_in", [False, True])
def test_theme_control_is_on_every_page(client, get_html, url, signed_in):
    if signed_in:
        client.force_login(UserFactory())
        url = "/" if url == "/login/" else url  # signed-in users are redirected off the login page

    html = get_html(url)

    select = re.search(r'<select aria-label="Theme">(.*?)</select>', html, re.DOTALL)
    assert select, "no Theme control"
    assert re.findall(r'<option value="(\w+)"[^>]*>(\w+)</option>', select.group(1)) == [
        ("light", "Light"),
        ("dark", "Dark"),
        ("system", "System"),
    ]


# messages and error pages: extra URLs next to the site's own (see @pytest.mark.urls)

MESSAGE_TEXT = "Saved & done."
SECRET = "internal detail"


def _act(request):
    messages.success(request, MESSAGE_TEXT)
    return redirect("/")


def _act_with_toast(request):
    messages.success(request, MESSAGE_TEXT, extra_tags="toast")
    return redirect("/")


def _refuse(request):
    raise PermissionDenied(SECRET)


def _missing(request):
    raise Http404(SECRET)


class ExtraUrls:
    urlpatterns = [
        path("", welcome, name="welcome"),
        path("act/", _act),
        path("act-toast/", _act_with_toast),
        path("refuse-here/", _refuse),
        path("missing-here/", _missing),
        path("", include("accounts.urls")),
    ]


@pytest.fixture
def extra_urls(settings):
    settings.ROOT_URLCONF = ExtraUrls


def test_message_is_shown_once_after_a_redirect(client, get_html, extra_urls):
    response = client.get("/act/")
    assert response["Location"] == "/"

    html = get_html()
    assert '<div class="messages" role="status">' in html
    assert '<p class="message success">Saved &amp; done.</p>' in html
    # above the page's content
    assert html.index('class="message success"') < html.index("<h1>")

    assert 'class="message ' not in get_html()


def test_toast_message_carries_its_tag_and_level(client, get_html, extra_urls):
    client.get("/act-toast/")

    html = get_html()
    start = html.index('<div class="messages" role="status">')
    status_region = html[start : html.index("</div>", start)]
    assert '<p class="message toast success">Saved &amp; done.</p>' in status_region

    assert 'class="message ' not in get_html()


def test_forbidden_page(client):
    client.force_login(UserFactory(username="alice"))

    response = client.get("/posts/")
    html = response.content.decode()

    assert response.status_code == 403
    assert response["Content-Type"].startswith("text/html")
    assert '<p class="status-code">403</p>' in html
    assert "You do not have access to this page." in html
    assert '<a href="/">Go to the home page</a>' in html
    # inside the layout, with the header
    assert HOME_LINK in html
    assert '<span class="username">alice</span>' in html


@pytest.mark.parametrize("url", ["/no-such-page/", "/posts/?page=abc"])
def test_not_found_page(client, url):
    client.force_login(ReaderFactory())

    response = client.get(url)
    html = response.content.decode()

    assert response.status_code == 404
    assert response["Content-Type"].startswith("text/html")
    assert '<p class="status-code">404</p>' in html
    assert "The page you are looking for was not found." in html
    assert '<a href="/">Go to the home page</a>' in html
    assert HOME_LINK in html


@pytest.mark.parametrize(("url", "status"), [("/refuse-here/", 403), ("/missing-here/", 404)])
def test_error_pages_show_no_internal_details(client, extra_urls, url, status):
    response = client.get(url)
    html = response.content.decode()

    assert response.status_code == status
    assert f'<p class="status-code">{status}</p>' in html
    assert SECRET not in html
    assert url not in html
    assert url.strip("/") not in html


def test_csrf_failure_keeps_its_own_page():
    client = Client(enforce_csrf_checks=True)
    client.force_login(UserFactory())

    response = client.post("/logout/")
    html = response.content.decode()

    assert response.status_code == 403
    assert "status-code" not in html
    assert "You do not have access to this page." not in html
    assert 'class="site-header"' not in html


# browser tests: the frontend bundle against live_server, so `bun run build` first


def e2e(test):
    # live_server runs in another thread, so the test data must be committed
    return pytest.mark.e2e(pytest.mark.django_db(transaction=True)(test))


DARK = re.compile(r"\bdark\b")


@pytest.fixture
def console_errors(page: Page) -> list[str]:
    errors: list[str] = []

    def on_console(msg: ConsoleMessage) -> None:
        if msg.type == "error":
            errors.append(msg.text)

    page.on("console", on_console)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    return errors


@pytest.fixture
def site(orm_in_playwright_loop, live_server, built_bundle, page: Page) -> str:
    return live_server.url


def theme_control(page: Page):
    # a native select in the header
    return page.locator("header").get_by_role("combobox", name="Theme")


def choose_theme(page: Page, label: str) -> None:
    theme_control(page).select_option(label=label)


def expect_dark(page: Page, dark: bool) -> None:
    html = expect(page.locator("html"))
    if dark:
        html.to_have_class(DARK)
    else:
        html.not_to_have_class(DARK)


@e2e
@pytest.mark.parametrize("os_scheme", ["dark", "light"])
def test_theme_defaults_to_the_os_setting(site, page: Page, console_errors, os_scheme):
    page.emulate_media(color_scheme=os_scheme)
    page.goto(f"{site}/")

    expect_dark(page, os_scheme == "dark")
    expect(theme_control(page)).to_have_value("system")
    assert console_errors == []


@e2e
def test_choosing_a_theme_applies_at_once_and_survives_reload(
    site, page: Page, console_errors
):
    page.emulate_media(color_scheme="light")
    page.goto(f"{site}/")
    # survives only if choosing does not reload the page
    page.evaluate("window.__noReload = true")

    choose_theme(page, "Dark")
    expect_dark(page, True)
    expect(page).to_have_url(f"{site}/")
    assert page.evaluate("window.__noReload") is True

    page.reload()
    expect_dark(page, True)
    expect(theme_control(page)).to_have_value("dark")
    assert console_errors == []


@e2e
def test_light_choice_overrides_a_dark_os_and_ignores_os_changes(
    site, page: Page, console_errors
):
    page.emulate_media(color_scheme="dark")
    page.goto(f"{site}/")

    choose_theme(page, "Light")
    expect_dark(page, False)

    page.emulate_media(color_scheme="light")
    page.emulate_media(color_scheme="dark")
    expect_dark(page, False)
    assert console_errors == []


@e2e
def test_system_follows_os_changes_live(site, page: Page, console_errors):
    page.emulate_media(color_scheme="light")
    page.goto(f"{site}/")
    expect_dark(page, False)

    page.emulate_media(color_scheme="dark")
    expect_dark(page, True)
    page.emulate_media(color_scheme="light")
    expect_dark(page, False)
    assert console_errors == []


@e2e
def test_unrecognized_stored_theme_behaves_as_system(site, page: Page, console_errors):
    page.add_init_script('localStorage.setItem("theme", "purple")')
    page.emulate_media(color_scheme="dark")
    page.goto(f"{site}/")

    expect_dark(page, True)
    expect(theme_control(page)).to_have_value("system")
    assert console_errors == []


@e2e
def test_saved_theme_applies_before_the_frontend_script_runs(site, page: Page):
    page.add_init_script('localStorage.setItem("theme", "dark")')
    page.emulate_media(color_scheme="light")
    # without the bundle only the inline script in base.html can set the theme
    page.route("**/*.js", lambda route: route.abort())
    page.goto(f"{site}/")

    expect_dark(page, True)


@e2e
def test_theme_control_on_login_and_choice_survives_sign_in(
    site, page: Page, console_errors
):
    UserFactory(username="alice")
    page.emulate_media(color_scheme="light")
    page.goto(f"{site}/login/")
    expect(theme_control(page)).to_be_visible()

    choose_theme(page, "Dark")
    page.get_by_label("Username").fill("alice")
    page.get_by_label("Password").fill("password")  # UserFactory's default
    page.get_by_role("button", name="Log in").click()

    expect(page.locator("header").get_by_text("alice")).to_be_visible()
    expect(theme_control(page)).to_have_value("dark")
    expect_dark(page, True)
    page.reload()
    expect_dark(page, True)
    assert console_errors == []


# header browser tests


def site_nav(page: Page):
    return page.get_by_role("navigation", name="Site")


def log_in(page: Page, site: str, username: str) -> None:
    page.goto(f"{site}/login/")
    page.get_by_label("Username").fill(username)
    page.get_by_label("Password").fill("password")  # UserFactory's default
    page.get_by_role("button", name="Log in").click()
    expect(page.locator("header").get_by_text(username)).to_be_visible()


@pytest.fixture
def reader_site(site, page: Page) -> str:
    """The site, with the browser signed in as a reader: only readers see "Posts"."""
    ReaderFactory(username="reader")
    log_in(page, site, "reader")
    return site


@e2e
def test_header_marks_the_current_section(reader_site, page: Page, console_errors):
    site = reader_site
    page.goto(f"{site}/")
    home = site_nav(page).get_by_role("link", name="Home")
    posts = site_nav(page).get_by_role("link", name="Posts")
    expect(home).to_have_attribute("aria-current", "page")
    expect(posts).not_to_have_attribute("aria-current", "page")

    posts.click()
    expect(page).to_have_url(f"{site}/posts/")
    expect(posts).to_have_attribute("aria-current", "page")
    expect(home).not_to_have_attribute("aria-current", "page")

    home.click()
    expect(page).to_have_url(f"{site}/")
    expect(home).to_have_attribute("aria-current", "page")
    assert console_errors == []


@e2e
def test_posts_is_hidden_from_anonymous_visitors(site, page: Page, console_errors):
    page.goto(f"{site}/")

    expect(site_nav(page).get_by_role("link", name="Home")).to_be_visible()
    expect(site_nav(page).get_by_role("link", name="Posts")).to_have_count(0)
    assert console_errors == []


@e2e
def test_posts_is_hidden_from_users_without_the_permission(
    site, page: Page, console_errors
):
    UserFactory(username="plain")
    log_in(page, site, "plain")

    expect(site_nav(page).get_by_role("link", name="Home")).to_be_visible()
    expect(site_nav(page).get_by_role("link", name="Posts")).to_have_count(0)
    assert console_errors == []


@e2e
def test_posts_appears_after_a_reader_logs_in(site, page: Page, console_errors):
    ReaderFactory(username="reader")
    log_in(page, site, "reader")

    expect(site_nav(page).get_by_role("link", name="Posts")).to_be_visible()
    assert console_errors == []


@e2e
def test_forbidden_page_shows_inside_the_layout(
    reader_site, page: Page, console_errors
):
    # the reader loses access while the page still shows "Posts", then follows it
    User.objects.get(username="reader").groups.clear()

    site_nav(page).get_by_role("link", name="Posts").click()

    expect(page.get_by_role("heading", name="No access")).to_be_visible()
    expect(page).to_have_url(f"{reader_site}/posts/")
    expect(site_nav(page)).to_be_visible()
    expect(site_nav(page).get_by_role("link", name="Posts")).to_have_count(0)
    expect(page.get_by_role("link", name="Go to the home page")).to_be_visible()
    # the browser logs the 403 response itself; nothing else may fail
    assert [e for e in console_errors if "status of 403" not in e] == []


@e2e
def test_login_page_has_the_header_and_links_home(
    site, settings, page: Page, console_errors
):
    page.goto(f"{site}/login/")

    expect(site_nav(page)).to_be_visible()
    expect(theme_control(page)).to_be_visible()
    page.get_by_role("link", name=settings.SITE_NAME).click()

    expect(page).to_have_url(f"{site}/")
    assert console_errors == []


@e2e
@pytest.mark.parametrize("path", ["/", "/posts/", "/login/"])
def test_narrow_screen_shows_the_header_without_a_menu_or_sideways_scroll(
    reader_site, settings, page: Page, console_errors, path
):
    if path == "/login/":
        page.locator("header").get_by_role("button", name="Log out").click()
    page.set_viewport_size({"width": 320, "height": 700})
    page.emulate_media(color_scheme="light")
    page.goto(f"{reader_site}{path}")

    expect(page.locator("header").get_by_role("link", name=settings.SITE_NAME)).to_be_visible()
    expect(site_nav(page).get_by_role("link", name="Home")).to_be_visible()
    if path != "/login/":
        expect(site_nav(page).get_by_role("link", name="Posts")).to_be_visible()
    expect(theme_control(page)).to_be_visible()
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )

    choose_theme(page, "Dark")
    expect_dark(page, True)
    assert console_errors == []


# message browser test: "/" carries a server message on every request

FLASH_TEXT = "Hello from the server."


def _welcome_with_message(request):
    messages.info(request, FLASH_TEXT)
    return welcome(request)


class FlashUrls:
    urlpatterns = [path("", _welcome_with_message), path("", include("accounts.urls"))]


@e2e
def test_message_shows_in_the_page(site, settings, page: Page, console_errors):
    settings.ROOT_URLCONF = FlashUrls
    page.goto(f"{site}/")

    message = page.get_by_role("status").get_by_text(FLASH_TEXT)
    expect(message).to_be_visible()
    expect(message).to_have_class(re.compile(r"\binfo\b"))
    assert console_errors == []


# toast browser tests: "/" carries an ordinary message and a toast, "/toast-only/" a toast, "/plain/" nothing

TOAST_TEXT = "Saved as a toast."


def _welcome_with_both(request):
    messages.info(request, FLASH_TEXT)
    messages.success(request, TOAST_TEXT, extra_tags="toast")
    return welcome(request)


def _welcome_with_toast(request):
    messages.success(request, TOAST_TEXT, extra_tags="toast")
    return welcome(request)


class ToastUrls:
    urlpatterns = [
        path("", _welcome_with_both),
        path("toast-only/", _welcome_with_toast),
        path("plain/", welcome),
        path("", include("accounts.urls")),
    ]


@pytest.fixture
def toast_site(site, settings) -> str:
    settings.ROOT_URLCONF = ToastUrls
    return site


def toast(page: Page):
    return page.get_by_role("status").get_by_text(TOAST_TEXT)


def box_of(locator) -> dict[str, float]:
    box = locator.bounding_box()
    assert box, "element has no box"
    return box


def viewport_of(page: Page) -> tuple[int, int]:
    size = page.viewport_size
    assert size, "no viewport"
    return size["width"], size["height"]


def animation_of(locator) -> dict[str, str]:
    return locator.evaluate(
        """el => {
            const s = getComputedStyle(el);
            return {
                name: s.animationName,
                delay: s.animationDelay,
                duration: s.animationDuration,
                fill: s.animationFillMode,
                timing: s.animationTimingFunction,
                state: s.animationPlayState,
            };
        }"""
    )


def finish_animations(page: Page) -> None:
    """Jump to the end of every animation, so no test waits out the toast's five seconds."""
    page.evaluate("document.getAnimations().forEach((animation) => animation.finish())")


def expect_inside_window_at_the_bottom(page: Page, locator) -> None:
    width, height = viewport_of(page)
    box = box_of(locator)
    assert box["x"] >= 0
    assert box["x"] + box["width"] <= width
    assert box["y"] > height / 2
    assert box["y"] + box["height"] <= height


@e2e
def test_toast_floats_at_the_bottom_and_an_ordinary_message_stays_above(
    toast_site, page: Page, console_errors
):
    page.goto(f"{toast_site}/")

    expect(toast(page)).to_be_visible()
    expect(toast(page)).to_have_class(re.compile(r"\bsuccess\b"))
    expect(toast(page)).to_have_css("position", "fixed")
    expect_inside_window_at_the_bottom(page, toast(page))
    header = box_of(page.locator("header"))
    assert box_of(toast(page))["y"] >= header["y"] + header["height"]

    ordinary = box_of(page.get_by_role("status").get_by_text(FLASH_TEXT))
    assert ordinary["y"] + ordinary["height"] <= box_of(page.get_by_role("heading", level=1))["y"]
    assert console_errors == []


@e2e
def test_toast_does_not_move_the_content(toast_site, page: Page, console_errors):
    heading = page.get_by_role("heading", level=1)
    page.goto(f"{toast_site}/plain/")
    expect(page.get_by_role("status").locator(".message")).to_have_count(0)
    without_messages = box_of(heading)["y"]

    page.goto(f"{toast_site}/toast-only/")

    expect(toast(page)).to_be_visible()
    assert box_of(heading)["y"] == without_messages
    assert console_errors == []


@e2e
def test_toast_fits_a_narrow_screen(toast_site, page: Page, console_errors):
    page.set_viewport_size({"width": 320, "height": 700})
    page.goto(f"{toast_site}/")

    expect(toast(page)).to_be_visible()
    expect_inside_window_at_the_bottom(page, toast(page))
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
    assert console_errors == []


@e2e
def test_toast_leaves_after_five_seconds_and_the_ordinary_message_stays(
    toast_site, page: Page, console_errors
):
    page.goto(f"{toast_site}/")
    expect(toast(page)).to_be_visible()

    animation = animation_of(toast(page))
    assert (animation["delay"], animation["duration"]) == ("5s", "0.5s")
    assert animation["fill"] == "forwards"
    assert animation["timing"] == "ease"  # a fade

    finish_animations(page)

    expect(toast(page)).to_be_hidden()
    expect(page.get_by_role("status").get_by_text(FLASH_TEXT)).to_be_visible()
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    assert console_errors == []


@e2e
def test_pointer_on_the_toast_pauses_its_exit(toast_site, page: Page, console_errors):
    page.goto(f"{toast_site}/")
    assert animation_of(toast(page))["state"] == "running"

    toast(page).hover()
    assert animation_of(toast(page))["state"] == "paused"

    page.mouse.move(0, 0)
    assert animation_of(toast(page))["state"] == "running"
    assert console_errors == []


@e2e
def test_toast_leaves_without_a_fade_under_reduced_motion(
    toast_site, page: Page, console_errors
):
    page.emulate_media(reduced_motion="reduce")
    page.goto(f"{toast_site}/")
    expect(toast(page)).to_be_visible()

    animation = animation_of(toast(page))
    assert (animation["delay"], animation["duration"]) == ("5s", "0.5s")
    assert animation["timing"].startswith("steps(1")

    finish_animations(page)
    expect(toast(page)).to_be_hidden()
    assert console_errors == []


@e2e
def test_toast_shows_and_leaves_without_javascript(toast_site, page: Page):
    page.route("**/*.js", lambda route: route.abort())
    page.goto(f"{toast_site}/")

    expect(toast(page)).to_be_visible()
    expect_inside_window_at_the_bottom(page, toast(page))
    animation = animation_of(toast(page))
    assert animation["name"] == "toast-leave"
    assert (animation["delay"], animation["duration"]) == ("5s", "0.5s")
    assert animation["fill"] == "forwards"

    finish_animations(page)
    expect(toast(page)).to_be_hidden()
