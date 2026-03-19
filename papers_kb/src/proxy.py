"""NUS proxy URL helper for institutional access."""

from __future__ import annotations

import os
from urllib.parse import quote


NUS_PROXY_BASE = "https://libproxy1.nus.edu.sg/login?url="


def proxy_url(target_url: str, proxy_base: str | None = None) -> str:
    """Generate a proxied URL for institutional access.

    Args:
        target_url: The URL to access through the proxy.
        proxy_base: Override proxy base URL. Defaults to NUS proxy.

    Returns:
        The proxied URL string.
    """
    base = proxy_base or os.getenv("NUS_PROXY_URL", NUS_PROXY_BASE)
    return f"{base}{quote(target_url, safe='')}"


def doi_to_proxy_url(doi: str) -> str:
    """Convert a DOI to a proxied URL via doi.org."""
    target = f"https://doi.org/{doi}"
    return proxy_url(target)
