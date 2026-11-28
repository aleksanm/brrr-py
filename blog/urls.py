from django.urls import path

from .views import post_create, post_detail, post_list

urlpatterns = [
    path("posts/", post_list, name="post_list"),
    # before the slug route, which matches "new" too; services.RESERVED_SLUGS keeps posts off that slug
    path("posts/new/", post_create, name="post_create"),
    path("posts/<slug:slug>/", post_detail, name="post_detail"),
]
