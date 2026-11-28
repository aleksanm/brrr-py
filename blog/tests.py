import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from importlib import import_module
from urllib.parse import parse_qs, urlsplit

import pytest
from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.contrib.postgres.search import SearchQuery
from django.db import IntegrityError, connection
from django.db.models import ProtectedError
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from playwright.sync_api import Dialog, Page, expect

from accounts.factories import UserFactory

from . import services
from .factories import AuthorFactory, CategoryFactory, PostFactory, ReaderFactory
from .forms import PostForm
from .models import Post, Tag
from .tasks import embed_post, notify_subscribers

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


def blog_permission(codename):
    return Permission.objects.get(content_type__app_label="blog", codename=codename)


@pytest.fixture
def authors():
    """The Authors group, made by the data migration's own function, for the same reason as `readers`."""
    migration = import_module("blog.migrations.0005_authors_group")
    with connection.schema_editor() as schema_editor:
        migration.create_authors_group(apps, schema_editor)
    return Group.objects.get(name="Authors")


def test_authors_group_holds_exactly_add_and_view_post(authors):
    assert sorted(
        (p.content_type.app_label, p.codename) for p in authors.permissions.all()
    ) == [("blog", "add_post"), ("blog", "view_post")]


def test_authors_migration_can_run_again_and_keeps_staff_additions(authors):
    authors.permissions.add(blog_permission("change_post"))

    migration = import_module("blog.migrations.0005_authors_group")
    with connection.schema_editor() as schema_editor:
        migration.create_authors_group(apps, schema_editor)

    assert Group.objects.filter(name="Authors").count() == 1
    assert sorted(p.codename for p in authors.permissions.all()) == [
        "add_post",
        "change_post",
        "view_post",
    ]


def test_author_factory_makes_users_allowed_to_add_and_view_posts():
    author = AuthorFactory()

    assert author.has_perm("blog.add_post")
    assert author.has_perm("blog.view_post")
    assert not author.is_staff
    assert not UserFactory().has_perm("blog.add_post")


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
    html = html_of(client, url)
    # the page's own links: the header links to /posts/new/
    return [title for _slug, title in POST_LINK.findall(html[html.index("<main>") :])]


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


# --- creating a published post (blog.services.create_post)


@pytest.fixture
def author():
    return AuthorFactory(username="alice")


@pytest.fixture
def queued(monkeypatch):
    """The jobs queued, as (task name, post id), in place of sending them to the broker."""
    calls: list[tuple[str, int]] = []
    for task in [notify_subscribers, embed_post]:
        name = task.__name__
        monkeypatch.setattr(
            task, "delay", lambda post_id, name=name: calls.append((name, post_id))
        )
    return calls


def create(title, author=None, category=None):
    return services.create_post(
        author=author or UserFactory(),
        title=title,
        body="Body",
        category=category or CategoryFactory(),
    )


@pytest.mark.parametrize(
    ("title", "slug"),
    [
        ("Hello, World!", "hello-world"),
        ("Rīgas ziņas", "rigas-zinas"),
        ("under_score - and -- hyphens", "under_score-and-hyphens"),
        ("!!!", "post"),
        ("Привет", "post"),
        ("New", "new-2"),
    ],
)
def test_slug_is_derived_from_the_title(title, slug):
    assert create(title).slug == slug


def test_slug_of_a_long_title_is_cut_to_50_without_a_trailing_hyphen():
    title = "abcd " * 40  # 200 characters, and the 50th character of its slug is a hyphen
    assert len(title) == 200

    assert create(title).slug == "-".join(["abcd"] * 10)


def test_taken_slug_gets_the_lowest_free_number():
    PostFactory(slug="hello", published=True)

    assert create("Hello").slug == "hello-2"
    assert create("Hello").slug == "hello-3"

    Post.objects.get(slug="hello-2").delete()
    assert create("Hello").slug == "hello-2"


def test_slug_taken_by_a_draft_counts():
    PostFactory(slug="hello", draft=True)

    assert create("Hello").slug == "hello-2"


def test_reserved_slug_numbering_continues():
    assert create("New").slug == "new-2"
    assert create("New").slug == "new-3"


def test_suffix_fits_within_50_characters():
    PostFactory(slug="a" * 50)

    assert create("a" * 50).slug == "a" * 48 + "-2"

    # a cut that would leave a hyphen before the suffix
    PostFactory(slug="b" * 47 + "-cd")
    assert create("b" * 47 + " cd").slug == "b" * 47 + "-2"


def test_two_digit_suffix_fits_within_50_characters():
    PostFactory(slug="a" * 50)
    for n in range(2, 10):
        PostFactory(slug="a" * 48 + f"-{n}")

    assert create("a" * 50).slug == "a" * 47 + "-10"


def test_create_post_publishes_with_author_date_and_no_tags(author, category):
    before = timezone.now()

    post = services.create_post(
        author=author, title="Hello world", body="First line", category=category
    )

    post = Post.objects.get(pk=post.pk)
    assert (post.title, post.slug, post.body) == ("Hello world", "hello-world", "First line")
    assert post.category == category
    assert post.author == author
    assert post.status == Post.Status.PUBLISHED
    assert post.published_at is not None
    assert before <= post.published_at <= timezone.now()
    assert list(post.tags.all()) == []
    assert Post.objects.count() == 1


def test_create_post_queues_both_jobs_once_on_commit(
    queued, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        post = create("Hello")
        assert queued == []  # nothing before the commit

    assert sorted(queued) == [("embed_post", post.pk), ("notify_subscribers", post.pk)]


def test_create_post_retries_when_the_slug_is_taken_at_insert(
    monkeypatch, queued, django_capture_on_commit_callbacks
):
    PostFactory(slug="hello")
    free_slug = services._free_slug
    answers = iter(["hello"])  # what a concurrent author's insert would leave behind
    monkeypatch.setattr(
        services, "_free_slug", lambda title: next(answers, None) or free_slug(title)
    )

    with django_capture_on_commit_callbacks(execute=True):
        post = create("Hello")

    assert post.slug == "hello-2"
    assert Post.objects.filter(title="Hello").count() == 1
    assert len(queued) == 2


def test_create_post_gives_up_after_three_collisions(monkeypatch):
    PostFactory(slug="hello")
    attempts: list[str] = []
    monkeypatch.setattr(
        services, "_free_slug", lambda title: attempts.append(title) or "hello"
    )

    with pytest.raises(IntegrityError):
        create("Hello")

    assert len(attempts) == 3


# --- the create form (PostForm)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"title": ""}, "title"),
        ({"title": "   "}, "title"),
        ({"title": "x" * 201}, "title"),
        ({"body": ""}, "body"),
        ({"body": " \n \r\n  "}, "body"),
        ({"category": ""}, "category"),
        ({"category": "999999"}, "category"),
        ({"category": "news"}, "category"),
    ],
)
def test_post_form_rejects_a_bad_value_on_its_field(category, change, field):
    data = {"title": "Hello", "category": str(category.pk), "body": "Text"} | change

    form = PostForm(data)

    assert not form.is_valid()
    assert list(form.errors) == [field]


def test_post_form_accepts_a_200_character_title_and_strips_whitespace(category):
    form = PostForm(
        {"title": f"  {'x' * 200}  ", "category": str(category.pk), "body": "\nText\n"}
    )

    assert form.is_valid()
    assert form.cleaned_data == {"title": "x" * 200, "category": category, "body": "Text"}


def test_post_form_with_no_data_has_an_error_on_every_field():
    form = PostForm({})

    assert sorted(form.errors) == ["body", "category", "title"]


# --- the create page


NEW = "/posts/new/"
PUBLISHED_MESSAGE = '<p class="message toast success">Post published.</p>'


@pytest.fixture
def author_client(client, author):
    client.force_login(author)
    return client


def valid_data(category, **extra):
    return {"title": "Hello world", "category": category.pk, "body": "First line"} | extra


def create_form(html):
    """The create form's own markup: the header has a form (Log out) and a select (Theme) too."""
    start = html.index('<form method="post" class="form wide">')
    return html[start : html.index("</form>", start)]


def test_author_who_is_not_staff_gets_the_form(author_client, author, category):
    response = author_client.get(NEW)

    assert not author.is_staff
    assert response.status_code == 200
    assert "<h1>New post</h1>" in response.content.decode()
    assert create_form(response.content.decode())


def test_superuser_without_groups_gets_the_form(client, category):
    client.force_login(UserFactory(is_superuser=True))

    assert client.get(NEW).status_code == 200


def test_direct_permission_gives_the_form(client, category):
    user = UserFactory()
    user.user_permissions.add(blog_permission("add_post"))
    client.force_login(user)

    assert client.get(NEW).status_code == 200


def test_joining_authors_lets_a_user_write_and_read(client, authors, category):
    user = UserFactory()
    client.force_login(user)
    assert client.get(NEW).status_code == 403

    user.groups.add(authors)

    assert client.get(NEW).status_code == 200
    assert client.get("/posts/").status_code == 200


@pytest.mark.parametrize("make_user", [ReaderFactory, lambda: UserFactory(is_staff=True)])
def test_create_page_refuses_users_without_add_post(client, category, make_user):
    client.force_login(make_user())

    response = client.get(NEW)
    html = response.content.decode()

    assert response.status_code == 403
    assert "Location" not in response
    assert '<p class="status-code">403</p>' in html
    assert "You do not have access to this page." in html


def test_submission_without_add_post_creates_nothing(client, category, queued):
    client.force_login(ReaderFactory())

    response = client.post(NEW, valid_data(category))

    assert response.status_code == 403
    assert not Post.objects.exists()


def test_anonymous_visitor_is_sent_from_the_create_page_to_log_in(client):
    response = client.get(NEW)

    assert response.status_code == 302
    # Django leaves the slashes of `next` unencoded; it is the same address as ?next=%2Fposts%2Fnew%2F
    assert response["Location"] == "/login/?next=/posts/new/"
    assert parse_qs(urlsplit(response["Location"]).query) == {"next": [NEW]}


def test_anonymous_submission_is_sent_to_log_in_and_creates_nothing(client, category):
    response = client.post(NEW, valid_data(category))

    assert response.status_code == 302
    assert response["Location"] == "/login/?next=/posts/new/"
    assert not Post.objects.exists()


def test_create_page_takes_only_get_and_post(author_client, category):
    assert author_client.put(NEW).status_code == 405


def test_create_form_has_title_category_and_body_and_nothing_else(author_client):
    CategoryFactory(name="Notes", slug="notes")
    CategoryFactory(name="News", slug="news")

    form = create_form(html_of(author_client, NEW))

    assert re.findall(r'<label for="(\w+)">(.*?)</label>', form) == [
        ("id_title", "Title"),
        ("id_category", "Category"),
        ("id_body", "Body"),
    ]
    # every control with a name: the three inputs and the CSRF token
    assert re.findall(r'<(input|select|textarea)\b[^>]*?\bname="(\w+)"', form) == [
        ("input", "csrfmiddlewaretoken"),
        ("input", "title"),
        ("select", "category"),
        ("textarea", "body"),
    ]
    assert len(re.findall(r"<(?:input|select|textarea)\b", form)) == 4
    # the empty first option makes the author choose
    options = re.findall(r'<option value="(\d*)"[^>]*>(.*?)</option>', form)
    assert options[0][0] == ""
    assert [label for _value, label in options[1:]] == ["News", "Notes"]
    assert re.search(r'<button type="submit"[^>]*>Publish</button>', form)


def test_create_page_without_categories_shows_a_note_and_no_form(author_client, queued):
    response = author_client.get(NEW)
    html = response.content.decode()
    main = html[html.index("<main>") :]

    assert response.status_code == 200
    assert "A post needs a category" in main
    assert not re.search(r"<(form|input|select|textarea|button)\b", main)

    response = author_client.post(NEW, {"title": "Hello", "body": "Text", "category": "1"})

    assert response.status_code == 200
    assert "A post needs a category" in response.content.decode()
    assert not Post.objects.exists()


def test_valid_submission_publishes_and_lands_on_the_post(
    author_client, author, category, queued, django_capture_on_commit_callbacks
):
    published("Older", 2)
    before = timezone.now()

    with django_capture_on_commit_callbacks(execute=True):
        response = author_client.post(NEW, valid_data(category))

    post = Post.objects.get(slug="hello-world")
    assert response.status_code == 302
    assert response["Location"] == "/posts/hello-world/"
    assert (post.title, post.body, post.category) == ("Hello world", "First line", category)
    assert post.author == author
    assert post.status == Post.Status.PUBLISHED
    assert post.published_at is not None
    assert before <= post.published_at <= timezone.now()
    assert list(post.tags.all()) == []
    assert sorted(queued) == [("embed_post", post.pk), ("notify_subscribers", post.pk)]

    html = html_of(author_client, "/posts/hello-world/")
    assert "<h1>Hello world</h1>" in html
    assert html.count(PUBLISHED_MESSAGE) == 1
    assert 'class="message ' not in html_of(author_client, "/posts/hello-world/")
    assert listed_titles(author_client) == ["Hello world", "Older"]


def test_author_without_view_post_lands_on_the_home_page(client, category):
    user = UserFactory()
    user.user_permissions.add(blog_permission("add_post"))
    client.force_login(user)

    response = client.post(NEW, valid_data(category))

    assert response.status_code == 302
    assert response["Location"] == "/"
    assert Post.objects.filter(slug="hello-world", author=user).exists()
    assert html_of(client, "/").count(PUBLISHED_MESSAGE) == 1


def test_submitted_author_status_slug_and_date_are_ignored(author_client, author, category):
    other = UserFactory()

    author_client.post(
        NEW,
        valid_data(
            category,
            author=other.pk,
            status=Post.Status.DRAFT,
            slug="my-own-slug",
            published_at="2020-01-01 00:00",
            tags="1",
        ),
    )

    post = Post.objects.get()
    assert post.author == author
    assert post.status == Post.Status.PUBLISHED
    assert post.slug == "hello-world"
    assert post.published_at is not None
    assert post.published_at.year != 2020


def test_duplicate_title_is_not_an_error(author_client, category):
    for expected in ["/posts/hello-world/", "/posts/hello-world-2/"]:
        assert author_client.post(NEW, valid_data(category))["Location"] == expected


def test_post_titled_new_does_not_shadow_the_create_page(author_client, category):
    response = author_client.post(NEW, valid_data(category, title="New"))

    assert response["Location"] == "/posts/new-2/"
    assert create_form(html_of(author_client, NEW))
    assert "<h1>New</h1>" in html_of(author_client, "/posts/new-2/")


def test_empty_submission_shows_three_errors_and_creates_nothing(
    author_client, category, queued, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = author_client.post(NEW, {})
    form = create_form(response.content.decode())

    assert response.status_code == 200
    assert form.count('<p class="field-error">') == 3
    for field in ["title", "category", "body"]:
        # the error follows its own input, before the field's closing tag
        after = form[form.index(f'name="{field}"') :]
        assert after.index('<p class="field-error">') < after.index("</div>")
    assert not Post.objects.exists()
    assert queued == []


def test_submission_without_a_body_keeps_the_other_values(
    author_client, category, queued, django_capture_on_commit_callbacks
):
    CategoryFactory(name="Notes", slug="notes")

    with django_capture_on_commit_callbacks(execute=True):
        response = author_client.post(NEW, valid_data(category, title="Kept <title>", body=""))
    form = create_form(response.content.decode())

    assert 'value="Kept &lt;title&gt;"' in form
    assert f'<option value="{category.pk}" selected>News</option>' in form
    assert form.count(" selected>") == 1
    assert form.count('<p class="field-error">') == 1
    assert form.index('name="body"') < form.index('<p class="field-error">')
    assert not Post.objects.exists()
    assert queued == []


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"body": " \n\n  "}, "body"),
        ({"title": "x" * 201}, "title"),
        ({"category": "999999"}, "category"),
    ],
)
def test_invalid_submission_shows_the_error_on_its_field(
    author_client, category, change, field
):
    response = author_client.post(NEW, valid_data(category) | change)
    form = create_form(response.content.decode())

    assert response.status_code == 200
    assert form.count('<p class="field-error">') == 1
    after = form[form.index(f'name="{field}"') :]
    assert after.index('<p class="field-error">') < after.index("</div>")
    assert not Post.objects.exists()


def test_submission_without_a_csrf_token_is_refused(author, category):
    client = Client(enforce_csrf_checks=True)
    client.force_login(author)

    response = client.post(NEW, valid_data(category))

    assert response.status_code == 403
    assert not Post.objects.exists()


def test_create_form_carries_a_csrf_token_that_is_accepted(author, category):
    client = Client(enforce_csrf_checks=True)
    client.force_login(author)
    form = create_form(html_of(client, NEW))
    token = re.search(r'name="csrfmiddlewaretoken" value="(\w+)"', form)
    assert token

    response = client.post(NEW, valid_data(category, csrfmiddlewaretoken=token.group(1)))

    assert response.status_code == 302
    assert Post.objects.count() == 1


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


# --- browser tests for the create form


@pytest.fixture
def author_site(
    orm_in_playwright_loop, live_server, built_bundle, queued, page: Page
) -> Iterator[str]:
    """The site, signed in as an author. `queued` stands in for the broker: live_server commits
    for real, so the on_commit hooks fire."""
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    AuthorFactory(username="author")
    page.goto(f"{live_server.url}/login/")
    page.get_by_label("Username").fill("author")
    page.get_by_label("Password").fill("password")  # UserFactory's default
    page.get_by_role("button", name="Log in").click()
    expect(page.locator("header").get_by_text("author")).to_be_visible()
    yield live_server.url
    assert errors == []


def site_nav(page: Page):
    return page.get_by_role("navigation", name="Site")


@e2e
def test_author_publishes_a_post_from_the_header_link(author_site, queued, page: Page):
    CategoryFactory(name="News", slug="news")
    CategoryFactory(name="Notes", slug="notes")
    new_post = site_nav(page).get_by_role("link", name="New post")

    new_post.click()
    expect(page).to_have_url(f"{author_site}/posts/new/")
    expect(new_post).to_have_attribute("aria-current", "page")
    expect(site_nav(page).get_by_role("link", name="Posts")).not_to_have_attribute(
        "aria-current", "page"
    )

    page.get_by_label("Title", exact=True).fill("Hello browser")
    page.get_by_label("Category", exact=True).select_option(label="Notes")
    page.get_by_label("Body", exact=True).fill("First line\nSecond line")
    page.get_by_role("button", name="Publish").click()

    expect(page).to_have_url(f"{author_site}/posts/hello-browser/")
    expect(page.get_by_role("heading", level=1)).to_have_text("Hello browser")
    expect(page.locator("article p")).to_have_text(["First line", "Second line"])

    # the confirmation is a toast: fixed at the bottom of the window, taking no space above the post
    message = page.get_by_role("status").get_by_text("Post published.")
    expect(message).to_be_visible()
    expect(message).to_have_css("position", "fixed")
    box, viewport = message.bounding_box(), page.viewport_size
    assert box and viewport
    assert viewport["height"] / 2 < box["y"]
    assert box["y"] + box["height"] <= viewport["height"]
    assert page.evaluate(
        """() => {
            const main = document.querySelector("main");
            const contentTop = main.getBoundingClientRect().top + parseFloat(getComputedStyle(main).paddingTop);
            return document.querySelector("main h1").getBoundingClientRect().top === contentTop;
        }"""
    )
    # it leaves by itself; finishing the animation stands in for the five seconds
    page.evaluate("document.getAnimations().forEach((animation) => animation.finish())")
    expect(message).to_be_hidden()
    expect(page.get_by_role("heading", level=1)).to_have_text("Hello browser")
    expect(page.locator("article p")).to_have_text(["First line", "Second line"])
    post = Post.objects.get(slug="hello-browser")
    assert (post.author.username, post.category.name) == ("author", "Notes")
    assert sorted(queued) == [("embed_post", post.pk), ("notify_subscribers", post.pk)]

    # the message is shown once
    page.reload()
    expect(page.get_by_role("status").get_by_text("Post published.")).to_have_count(0)


@e2e
@pytest.mark.parametrize("path", ["/", "/posts/new/"])
def test_narrow_screen_shows_an_authors_three_links(author_site, page: Page, path):
    CategoryFactory(name="News", slug="news")
    page.set_viewport_size({"width": 320, "height": 700})
    page.goto(f"{author_site}{path}")

    for name in ["Home", "Posts", "New post"]:
        link = site_nav(page).get_by_role("link", name=name, exact=True)
        expect(link).to_be_visible()
        box = link.bounding_box()
        assert box and box["x"] >= 0 and box["x"] + box["width"] <= 320
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
    if path == "/posts/new/":
        # the form's inputs fit too
        for label in ["Title", "Category", "Body"]:
            box = page.get_by_label(label, exact=True).bounding_box()
            assert box and box["x"] >= 0 and box["x"] + box["width"] <= 320
