"""NUS EZproxy URL rewriting for institutional access to paywalled content."""

from __future__ import annotations

from urllib.parse import quote

from .config import Settings


def proxied_url(url: str, settings: Settings) -> str:
    """Rewrite a URL through the NUS EZproxy.

    Mirrors the bookmarklet: javascript:void(location.href='<proxy_url>'+location.href)
    """
    if not settings.proxy.enabled:
        return url
    return f"{settings.proxy.url}{quote(url, safe='')}"


def doi_to_proxied_url(doi: str, settings: Settings) -> str:
    """Convert a DOI to a proxied URL."""
    if doi.startswith("http"):
        return proxied_url(doi, settings)
    return proxied_url(f"https://doi.org/{doi}", settings)
