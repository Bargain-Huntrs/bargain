"""Shared URL output-safety helpers."""

from typing import Optional
from urllib.parse import urlparse


def public_http_url(raw: Optional[str], *, max_length: int = 2048) -> Optional[str]:
    """Return only absolute http(s) URLs safe for client links and redirects.

    Feed rows originate from third-party scrapers/affiliate networks and can
    persist for months. Output boundaries must therefore reject javascript:,
    data:, intent:, malformed, and oversized values rather than trusting the
    ingestion path that first stored them.
    """
    value = (raw or "").strip()
    if not value or len(value) > max_length:
        return None
    try:
        parsed = urlparse(value)
    except ValueError:
        return None
    if parsed.scheme in ("http", "https") and parsed.hostname:
        return value
    return None
