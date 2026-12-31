
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMXRequests(AttributeGroup):
    _method: str | None = None
    _url: str | None = None

    METHODS = frozenset({"get", "post", "put", "patch", "delete"})

    def request(self, method: str, url: str) -> Self:
        method = method.lower()

        if method not in self.METHODS:
            raise ValueError(f"Unsupported HTMX method: {method}")

        self._method = method
        self._url = url
        return self

    def get(self, url: str) -> Self:
        return self.request("get", url)

    def post(self, url: str) -> Self:
        return self.request("post", url)

    def put(self, url: str) -> Self:
        return self.request("put", url)

    def patch(self, url: str) -> Self:
        return self.request("patch", url)

    def delete(self, url: str) -> Self:
        return self.request("delete", url)

    def clear(self) -> Self:
        self._method = None
        self._url = None
        return self

    def to_dict(self) -> dict[str, str]:
        if self._method is None or self._url is None:
            return {}

        return {f"hx-{self._method}": self._url}


