from django.conf import settings
from django.http import HttpRequest


def site(request: HttpRequest) -> dict[str, str]:
    """Values every template may use; the layout's header shows the site name."""
    return {"site_name": settings.SITE_NAME}
