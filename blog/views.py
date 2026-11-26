from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import InvalidPage, Paginator
from django.http import Http404, HttpRequest
from django.shortcuts import get_object_or_404, render

from .models import Post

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
