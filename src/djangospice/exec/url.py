from __future__ import annotations

from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


class URL:
    """Build URLs containing frontend-resolvable placeholders."""

    def __init__(self, **params: Any) -> None:
        self.params = params.copy()

    def add(self, **params: Any) -> URL:
        """Add or replace URL parameters."""
        self.params.update(params)
        return self

    def resolve(self, url: str) -> str:
        """Merge parameters into a URL while preserving placeholders."""
        parts = urlsplit(url)

        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        query.update(self.params)

        return urlunsplit((
            parts.scheme,
            parts.netloc,
            parts.path,
            urlencode(query, doseq=True, safe="{}[]"),
            parts.fragment,
        ))

    def to_dict(self) -> dict[str, Any]:
        return self.params.copy()