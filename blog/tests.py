import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from importlib import import_module

import pytest
from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.contrib.postgres.search import SearchQuery
from django.db import connection
from django.db.models import ProtectedError
from django.test.utils import CaptureQueriesContext
from playwright.sync_api import Dialog, Page, expect

from accounts.factories import UserFactory

from .factories import CategoryFactory, PostFactory, ReaderFactory
from .models import Post, Tag

pytestmark = pytest.mark.django_db


@pytest.fixture
def category():
    return CategoryFactory(name="News", slug="news")


@pytest.fixture
def post(category):
    return PostFactory(title="Hello", category=category, draft=True)


def test_new_post_defaults(post):
    assert post.status == Post.Status.DRAFT
    assert post.published_at is None
    assert post.embedding is None
    assert str(post) == "Hello"


def test_str(category):
    assert str(category) == "News"
    assert str(Tag(name="django")) == "django"


def test_posts_ordered_newest_first(post):
    newer = PostFactory(author=post.author, category=post.category)
    assert list(Post.objects.all()) == [newer, post]


def test_category_with_posts_cannot_be_deleted(post):
    with pytest.raises(ProtectedError):
        post.category.delete()


@pytest.fixture
def readers():
    """The Readers group, made by the data migration's own function. The test database is reused
    and browser tests flush it, so the row the migration wrote can't be relied on."""
    migration = import_module("blog.migrations.0004_readers_group")
    with connection.schema_editor() as schema_editor:
        migration.create_readers_group(apps, schema_editor)
    return Group.objects.get(name="Readers")


def test_readers_group_holds_exactly_view_post(readers):
    assert [
        (p.content_type.app_label, p.codename) for p in readers.permissions.all()
    ] == [("blog", "view_post")]


def test_readers_migration_can_run_again(readers):
    migration = import_module("blog.migrations.0004_readers_group")
    with connection.schema_editor() as schema_editor:
        migration.create_readers_group(apps, schema_editor)

    assert Group.objects.filter(name="Readers").count() == 1
    assert readers.permissions.count() == 1


def test_reader_factory_makes_users_allowed_to_view_posts():
    assert ReaderFactory().has_perm("blog.view_post")
    assert not UserFactory().has_perm("blog.view_post")


def test_search_vector_ignores_accents(post):
    post.body = "Kafejnīca Rīgā"
    post.save()
    query = SearchQuery("kafejnica riga", config="simple_unaccent")
    assert list(Post.objects.filter(search_vector=query)) == [post]


# --- public post pages


@pytest.fixture
def reader():
    return ReaderFactory()


@pytest.fixture
def reader_client(client, reader):
    client.force_login(reader)
    return client


def published(title, day, **kwargs):
    return PostFactory(
        title=title,
        published=True,
        published_at=datetime(2026, 10, day, tzinfo=UTC),
        **kwargs,
    )


def html_of(client, url="/posts/"):
    return client.get(url).content.decode()


POST_LINK = re.compile(r'<a href="/posts/([\w-]+)/">(.*?)</a>')


def listed_titles(client, url="/posts/"):
    return [title for _slug, title in POST_LINK.findall(html_of(client, url))]


def test_posts_list_shows_published_newest_first(reader_client):
    published("Old", 1)
    published("New", 3)
    published("Middle", 2)

    assert listed_titles(reader_client) == ["New", "Middle", "Old"]


def test_posts_list_leaves_out_drafts(reader_client):
    published("Out", 1)
    PostFactory(title="Hidden", draft=True)

    html = html_of(reader_client)

    assert listed_titles(reader_client) == ["Out"]
    assert "Hidden" not in html


def test_posts_list_entry_shows_title_link_category_and_date(reader_client, category):
    published("Hello", 2, slug="hello", category=category)

    html = html_of(reader_client)

    assert '<a href="/posts/hello/">Hello</a>' in html
    entry = html[html.index('<a href="/posts/hello/">') : html.index("</li>")]
    assert "News" in entry
    # 00:00 UTC in the server's time zone (Europe/Riga)
    assert '<time datetime="2026-10-02T03:00:00+03:00">' in entry


def test_posts_list_on_empty_site(reader_client):
    response = reader_client.get("/posts/")
    html = response.content.decode()

    assert response.status_code == 200
    assert "No posts yet." in html
    assert listed_titles(reader_client) == []
    assert "?page=" not in html


@pytest.fixture
def twelve_posts():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    for n in range(1, 13):
        PostFactory(
            title=f"Post {n}", published=True, published_at=start + timedelta(days=n)
        )


def test_first_page_links_onward(reader_client, twelve_posts):
    html = html_of(reader_client)

    assert listed_titles(reader_client) == [f"Post {n}" for n in range(12, 2, -1)]
    assert '<a href="?page=2" rel="next">Next</a>' in html
    assert 'rel="prev"' not in html
    assert "Page 1 of 2" in html


def test_second_page_links_back(reader_client, twelve_posts):
    html = html_of(reader_client, "/posts/?page=2")

    assert listed_titles(reader_client, "/posts/?page=2") == ["Post 2", "Post 1"]
    assert '<a href="?page=1" rel="prev">Previous</a>' in html
    assert 'rel="next"' not in html
    assert "Page 2 of 2" in html


@pytest.mark.parametrize("page", ["3", "abc", "0", "-1"])
def test_out_of_range_or_malformed_page_is_404(reader_client, twelve_posts, page):
    assert reader_client.get(f"/posts/?page={page}").status_code == 404


def test_post_page_shows_the_post(reader_client, category):
    published("Hello", 2, slug="hello", category=category, body="Line one\nLine two")

    response = reader_client.get("/posts/hello/")
    html = response.content.decode()

    assert response.status_code == 200
    article = html[html.index("<article>") : html.index("</article>")]
    assert "<h1>Hello</h1>" in article
    assert "News" in article
    assert '<time datetime="2026-10-02T03:00:00+03:00">' in article
    assert re.findall(r"<p>(.*?)</p>", article) == ["Line one", "Line two"]
    assert '<a href="/posts/">All posts</a>' in html


def test_post_body_blank_lines_make_no_paragraphs(reader_client):
    published("Lines", 2, slug="lines", body="First line\n\n   \nSecond line\r\nThird line\n")

    article = html_of(reader_client, "/posts/lines/")
    article = article[article.index("<article>") : article.index("</article>")]

    assert re.findall(r"<p>(.*?)</p>", article) == [
        "First line",
        "Second line",
        "Third line",
    ]


def test_post_markup_is_escaped(reader_client):
    published(
        "<i>Title</i>", 2, slug="markup", body="<script>alert(1)</script><b>bold</b>"
    )

    for url in ["/posts/markup/", "/posts/"]:
        html = html_of(reader_client, url)
        assert "&lt;i&gt;Title&lt;/i&gt;" in html
        assert "<i>Title</i>" not in html
    html = html_of(reader_client, "/posts/markup/")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;&lt;b&gt;bold&lt;/b&gt;" in html
    assert "<script>alert(1)" not in html
    assert "<b>bold</b>" not in html


def test_post_pages_do_not_load_the_embedding(reader_client):
    published("Hello", 2, slug="hello")

    for url in ["/posts/", "/posts/hello/"]:
        with CaptureQueriesContext(connection) as captured:
            assert reader_client.get(url).status_code == 200
        post_queries = [q["sql"] for q in captured if 'FROM "blog_post"' in q["sql"]]
        assert post_queries
        assert not any("embedding" in sql or "search_vector" in sql for sql in post_queries)


def test_draft_post_page_is_404_even_for_staff(reader_client, client, post):
    assert reader_client.get(f"/posts/{post.slug}/").status_code == 404

    client.force_login(UserFactory(is_staff=True, is_superuser=True))
    assert client.get(f"/posts/{post.slug}/").status_code == 404


def test_unknown_post_is_404(reader_client):
    assert reader_client.get("/posts/no-such-post/").status_code == 404


# --- who may read posts


def test_group_permission_lets_a_non_staff_user_read(client, readers):
    user = UserFactory(is_staff=False)
    user.groups.add(readers)
    client.force_login(user)

    response = client.get("/posts/")

    assert response.status_code == 200
    assert "<h1>Posts</h1>" in response.content.decode()


def test_direct_permission_lets_a_user_read_a_post(client):
    published("Hello", 2, slug="hello")
    user = UserFactory()
    user.user_permissions.add(
        Permission.objects.get(content_type__app_label="blog", codename="view_post")
    )
    client.force_login(user)

    response = client.get("/posts/hello/")

    assert response.status_code == 200
    assert "<h1>Hello</h1>" in response.content.decode()


def test_superuser_reads_without_groups(client):
    client.force_login(UserFactory(is_superuser=True))

    assert client.get("/posts/").status_code == 200


@pytest.mark.parametrize(
    ("url", "next_"),
    [
        ("/posts/?page=2", "/posts/%3Fpage%3D2"),
        ("/posts/hello/", "/posts/hello/"),
        ("/posts/no-such-post/", "/posts/no-such-post/"),
    ],
)
def test_anonymous_visitor_is_sent_to_log_in(client, url, next_):
    published("Hello", 2, slug="hello")

    response = client.get(url)

    assert response.status_code == 302
    assert response["Location"] == f"/login/?next={next_}"
    assert b"Hello" not in response.content


@pytest.mark.parametrize("url", ["/posts/", "/posts/hello/", "/posts/no-such-post/"])
@pytest.mark.parametrize("is_staff", [False, True])
def test_user_without_permission_is_refused(client, url, is_staff):
    published("Hello", 2, slug="hello")
    client.force_login(UserFactory(is_staff=is_staff))

    response = client.get(url)

    assert response.status_code == 403
    assert b"Hello" not in response.content


def test_joining_and_leaving_readers(client, readers):
    user = UserFactory()
    client.force_login(user)

    user.groups.add(readers)
    assert client.get("/posts/").status_code == 200

    user.groups.remove(readers)
    assert client.get("/posts/").status_code == 403


# --- browser tests: the frontend bundle against live_server, so `bun run build` first


def e2e(test):
    # live_server runs in another thread, so the test data must be committed
    return pytest.mark.e2e(pytest.mark.django_db(transaction=True)(test))


@pytest.fixture
def site(
    orm_in_playwright_loop, live_server, built_bundle, page: Page
) -> Iterator[str]:
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    # posts are for readers only
    ReaderFactory(username="reader")
    page.goto(f"{live_server.url}/login/")
    page.get_by_label("Username").fill("reader")
    page.get_by_label("Password").fill("password")  # UserFactory's default
    page.get_by_role("button", name="Log in").click()
    expect(page.locator("header").get_by_text("reader")).to_be_visible()
    yield live_server.url
    assert errors == []


@e2e
def test_post_title_opens_the_post(site, page: Page):
    published("Hello browser", 2, slug="hello-browser", body="Body text")

    page.goto(f"{site}/posts/")
    page.get_by_role("link", name="Hello browser").click()

    expect(page.get_by_role("heading", level=1)).to_have_text("Hello browser")
    expect(page).to_have_url(f"{site}/posts/hello-browser/")


@e2e
def test_post_body_markup_is_shown_literally(site, page: Page):
    body = "<script>alert(1)</script><b>bold</b>"
    published("Markup", 2, slug="markup", body=body)
    dialogs: list[str] = []

    def on_dialog(dialog: Dialog) -> None:
        dialogs.append(dialog.message)
        dialog.dismiss()

    page.on("dialog", on_dialog)

    page.goto(f"{site}/posts/markup/")

    expect(page.get_by_text(body)).to_be_visible()
    expect(page.locator("article b")).to_have_count(0)
    assert dialogs == []


@e2e
def test_post_body_lines_become_paragraphs(site, page: Page):
    published("Lines", 2, slug="lines", body="First line\n\nSecond line\nThird line")

    page.goto(f"{site}/posts/lines/")

    expect(page.locator("article p")).to_have_text(
        ["First line", "Second line", "Third line"]
    )
