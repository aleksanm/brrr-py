from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    pass  # add fields later, e.g. phone = models.CharField(...)
