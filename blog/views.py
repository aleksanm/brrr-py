from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import InvalidPage, Paginator
from django.http import Http404, HttpRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.views.decorators.http import require_http_methods

from accounts.models import User

from .forms import PostForm
from .models import Category, Post
from .services import create_post

PAGE_SIZE = 10


def _published(*extra_fields: str):
    # only the columns the templates print: the embedding alone is a 1024-float vector
    return (
        Post.objects.filter(status=Post.Status.PUBLISHED)
        .select_related("category")
        .only("title", "slug", "published_at", "category__name", *extra_fields)
        .order_by("-published_at", "-id")
    )


# anonymous visitors go to log in; signed-in users without the permission get 403, not a login loop
@login_required
@permission_required("blog.view_post", raise_exception=True)
def post_list(request: HttpRequest):
    paginator = Paginator(_published(), PAGE_SIZE)
    try:
        page = paginator.page(request.GET.get("page", "1"))
    except InvalidPage as e:
        raise Http404("No such page") from e
    return render(request, "blog/post_list.html", {"page": page})


@login_required
@permission_required("blog.view_post", raise_exception=True)
def post_detail(request: HttpRequest, slug: str):
    # drafts 404 for everyone, staff included: they preview drafts in the admin
    post = get_object_or_404(_published("body"), slug=slug)
    # the body is plain text: each non-blank line is a paragraph
    lines = [line for line in post.body.splitlines() if line.strip()]
    return render(request, "blog/post_detail.html", {"post": post, "lines": lines})


@require_http_methods(["GET", "POST"])
@login_required
@permission_required("blog.add_post", raise_exception=True)
def post_create(request: HttpRequest):
    user = request.user
    assert isinstance(user, User)  # login_required: never anonymous
    form = PostForm(request.POST) if request.method == "POST" else PostForm()
    if form.is_valid():
        post = create_post(
            author=user,
            title=form.cleaned_data["title"],
            body=form.cleaned_data["body"],
            category=form.cleaned_data["category"],
        )
        messages.success(request, gettext("Post published."), extra_tags="toast")
        # add_post can be granted without view_post: the post page would be a 403
        if user.has_perm("blog.view_post"):
            return redirect("post_detail", slug=post.slug)
        return redirect("welcome")
    # without a category there is nothing to choose, so the template shows a note instead of the form
    context = {"form": form, "has_categories": Category.objects.exists()}
    return render(request, "blog/post_form.html", context)
