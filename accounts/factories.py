from factory.declarations import LazyAttribute, LazyAttributeSequence
from factory.django import DjangoModelFactory, Password
from factory.faker import Faker

from .models import User


class UserFactory(DjangoModelFactory[User]):
    class Meta:
        model = User
        django_get_or_create = ("username",)

    class Params:
        base_name = Faker("user_name")

    username = LazyAttributeSequence(lambda o, n: f"{o.base_name}{n}")
    email = LazyAttribute(lambda o: f"{o.username}@example.com")
    first_name = Faker("first_name")
    last_name = Faker("last_name")
    password = Password("password")
