"""Fixtures for the frontend bundle: a stub manifest for ordinary tests, the real build for browser (e2e) tests."""

import json
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django_vite.core.asset_loader import DjangoViteAssetLoader


@pytest.fixture(autouse=True)
def vite_manifest(request, settings, tmp_path):
    """Production-mode django-vite with a stub manifest, so rendering a page needs neither `bun run build`
    nor the Vite dev server. Browser tests use `built_bundle` instead."""
    if "e2e" in request.keywords:
        yield
        return
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "frontend/app.js": {
                    "file": "assets/app-3f9a1c2b.js",
                    "src": "frontend/app.js",
                    "isEntry": True,
                },
                "frontend/app.css": {
                    "file": "assets/app-9e8d7c6b.css",
                    "src": "frontend/app.css",
                    "isEntry": True,
                },
            }
        )
    )
    settings.DJANGO_VITE = {"default": {"dev_mode": False, "manifest_path": manifest}}
    # django-vite caches its config in a singleton built at startup
    DjangoViteAssetLoader._instance = None
    yield
    DjangoViteAssetLoader._instance = None


@pytest.fixture
def built_bundle(settings):
    """django-vite in production mode with the real manifest, so no Vite dev server is needed."""
    manifest = (
        Path(django_settings.BASE_DIR) / "frontend" / "dist" / ".vite" / "manifest.json"
    )
    if not manifest.exists():
        pytest.skip("no frontend build: run `bun run build` first")
    settings.DJANGO_VITE = {"default": {"dev_mode": False, "manifest_path": manifest}}
    # django-vite caches its config in a singleton built at startup
    DjangoViteAssetLoader._instance = None
    yield
    DjangoViteAssetLoader._instance = None


@pytest.fixture(scope="session")
def orm_in_playwright_loop():
    """Playwright's sync API keeps an event loop running in the test thread, and Django's ORM refuses
    to run there by default. Session-scoped and requested first, so it covers test-database setup
    and teardown as well as the test body."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
        yield
