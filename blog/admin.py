from functools import partial

import anthropic
from django.contrib import admin
from django.db import transaction
from django.db.models import BooleanField, ExpressionWrapper, Q
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path

from .ask import ask
from .models import Category, Post, Tag
from .services import publish_post
from .tasks import embed_missing_posts, embed_post, notify_subscribers


@admin.action(description="Publish selected posts")
def publish_selected(modeladmin, request, queryset) -> None:
    for post in queryset.filter(status=Post.Status.DRAFT):
        publish_post(post)


@admin.action(description="Backfill embeddings for selected posts")
def embed_selected(modeladmin, request, queryset):
    ids = list(queryset.values_list("pk", flat=True))
    for pk in ids:
        embed_post.delay(pk)
    modeladmin.message_user(request, f"Queued embeddings for {len(ids)} posts.")


class EmbeddingFilter(admin.SimpleListFilter):
    title = "embedding"
    parameter_name = "embedding"

    def lookups(self, request, model_admin):
        return [("missing", "Missing"), ("present", "Present")]

    def queryset(self, request, queryset):
        if self.value() == "missing":
            return queryset.filter(embedding__isnull=True)
        if self.value() == "present":
            return queryset.filter(embedding__isnull=False)


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    actions = [publish_selected, embed_selected]

    list_display = [
        "title",
        "status",
        "category",
        "author",
        "published_at",
        "has_embedding",
    ]
    list_filter = ["status", EmbeddingFilter, "category", "tags"]
    search_fields = ["title", "body"]
    prepopulated_fields = {"slug": ["title"]}
    autocomplete_fields = ["category", "tags"]
    date_hierarchy = "published_at"

    def get_queryset(self, request):
        # don't pull 1024 floats per row just to render a checkmark
        return (
            super()
            .get_queryset(request)
            .defer("embedding")
            .annotate(
                _has_embedding=ExpressionWrapper(
                    Q(embedding__isnull=False), output_field=BooleanField()
                )
            )
        )

    @admin.display(boolean=True, ordering="_has_embedding", description="Embedded")
    def has_embedding(self, obj):
        return obj._has_embedding

    def get_urls(self):
        return [
            path(
                "ask/", self.admin_site.admin_view(self.ask_view), name="blog_post_ask"
            ),
            path(
                "backfill/",
                self.admin_site.admin_view(self.backfill_view),
                name="blog_post_backfill",
            ),
        ] + super().get_urls()

    def backfill_view(self, request):
        if request.method == "POST" and self.has_change_permission(request):
            embed_missing_posts.delay()
            self.message_user(
                request, "Queued backfill of all posts missing an embedding."
            )
        return redirect("admin:blog_post_changelist")

    def ask_view(self, request):
        ctx = {
            **self.admin_site.each_context(request),
            "title": "Ask Claude",
            "opts": self.model._meta,
        }
        if request.method == "POST":
            question = request.POST.get("question", "").strip()
            ctx["question"] = question
            if question:
                try:
                    ctx["answer"] = ask(question)
                except anthropic.APIError as e:
                    ctx["error"] = f"Anthropic API error: {e}"
        return TemplateResponse(request, "admin/blog/post/ask.html", ctx)

    def save_model(self, request, obj, form, change):
        became_published = (
            "status" in form.changed_data and obj.status == Post.Status.PUBLISHED
        )
        super().save_model(request, obj, form, change)
        if became_published:
            transaction.on_commit(partial(notify_subscribers.delay, obj.id))
            transaction.on_commit(partial(embed_post.delay, obj.id))


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ["name"]  # required for autocomplete above
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    search_fields = ["name"]
