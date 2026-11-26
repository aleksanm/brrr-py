from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.http import HttpRequest
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.views.decorators.http import require_http_methods, require_POST


def _safe_next(request: HttpRequest) -> str:
    """The `next` query parameter if it points into this site, else "". Off-site targets would make an open redirect."""
    target = request.GET.get("next", "")
    allowed = url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return target if allowed else ""


@require_http_methods(["GET", "POST"])
def login_view(request: HttpRequest):
    # a signed-in user always lands on LOGIN_REDIRECT_URL, whatever `next` says
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)
    # `next` lives only in the query string: the login form posts back to the URL it was opened at
    next_url = _safe_next(request)
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect(next_url or settings.LOGIN_REDIRECT_URL)
    else:
        form = AuthenticationForm(request)
    # the bound form re-renders the username; its password input never renders a value
    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request: HttpRequest):
    was_signed_in = request.user.is_authenticated
    logout(request)
    # after logout(), which flushes the session: the message goes out in the messages cookie
    if was_signed_in:
        messages.success(request, gettext("You have been logged out."))
    return redirect("/")
