from datetime import timedelta

import factory.random
from django.contrib.auth.models import Group, Permission
from django.utils import timezone
from django.utils.text import slugify
from factory.declarations import (
    LazyAttribute,
    LazyAttributeSequence,
    LazyFunction,
    PostGeneration,
    SubFactory,
    Trait,
)
from factory.django import DjangoModelFactory
from factory.faker import Faker

from accounts.factories import UserFactory
from accounts.models import User

from .models import Category, Post, Tag


class CategoryFactory(DjangoModelFactory[Category]):
    class Meta:
        model = Category
        django_get_or_create = ("name",)

    class Params:
        word = Faker("word")

    name = LazyAttributeSequence(lambda o, n: f"{o.word.title()} {n}")
    slug = LazyAttribute(lambda o: slugify(o.name))


class TagFactory(DjangoModelFactory[Tag]):
    class Meta:
        model = Tag
        django_get_or_create = ("name",)

    class Params:
        word = Faker("word")

    name = LazyAttributeSequence(lambda o, n: f"{o.word}{n}")


# factory.random.randgen is what reseed_random() seeds, so `seed --seed N` covers these


def _random_status() -> str:
    if factory.random.randgen.random() < 0.7:
        return Post.Status.PUBLISHED
    return Post.Status.DRAFT


def _published_at(post) -> object:
    if post.status != Post.Status.PUBLISHED:
        return None
    return timezone.now() - timedelta(days=factory.random.randgen.uniform(0, 365))


def _set_tags(post: Post, create: bool, extracted, **kwargs) -> None:
    if create and extracted:
        post.tags.set(extracted)


class PostFactory(DjangoModelFactory[Post]):
    """Random status by default; pass published=True or draft=True to pin it."""

    class Meta:
        model = Post
        skip_postgeneration_save = True  # tags.set() writes the m2m rows itself

    class Params:
        published = Trait(status=Post.Status.PUBLISHED)
        draft = Trait(status=Post.Status.DRAFT)

    title = Faker("catch_phrase")
    slug = LazyAttributeSequence(lambda o, n: f"{slugify(o.title)[:40]}-{n}")
    body = Faker("text", max_nb_chars=2000)
    status = LazyFunction(_random_status)
    published_at = LazyAttribute(_published_at)
    author = SubFactory(UserFactory)
    category = SubFactory(CategoryFactory)
    tags = PostGeneration(_set_tags)


def _join_group(user: User, name: str, *codenames: str) -> None:
    # get_or_create, not get: transactional tests flush the group the migration made
    group, _ = Group.objects.get_or_create(name=name)
    group.permissions.add(
        *Permission.objects.filter(
            content_type__app_label="blog", codename__in=codenames
        )
    )
    user.groups.add(group)


def _join_readers(user: User, create: bool, extracted, **kwargs) -> None:
    if create:
        _join_group(user, "Readers", "view_post")


def _join_authors(user: User, create: bool, extracted, **kwargs) -> None:
    if create:
        _join_group(user, "Authors", "add_post", "view_post")


class ReaderFactory(UserFactory):
    """A user in the Readers group, so allowed to view posts."""

    class Meta:
        skip_postgeneration_save = True  # groups.add() writes the m2m row itself

    readers = PostGeneration(_join_readers)


class AuthorFactory(UserFactory):
    """A user in the Authors group, so allowed to add and to view posts."""

    class Meta:
        skip_postgeneration_save = True  # groups.add() writes the m2m row itself

    authors = PostGeneration(_join_authors)
