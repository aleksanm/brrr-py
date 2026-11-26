from django.http import HttpRequest
from django.shortcuts import render

from blog.models import Post


def welcome(request: HttpRequest):
    return render(
        request,
        "core/welcome.html",
        {
            "published_post_count": Post.objects.filter(
                status=Post.Status.PUBLISHED
            ).count(),
        },
    )
