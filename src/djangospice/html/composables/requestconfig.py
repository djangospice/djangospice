
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Self

from .base import AttributeGroup


@dataclass(slots=True)
class HTMXRequestConfig(AttributeGroup):
    _include: str | None = None
    _params: str | None = None
    _vals: dict[str, Any] | str = field(default_factory=dict)
    _headers: dict[str, Any] | str = field(default_factory=dict)
    _encoding: str | None = None
    _ext: str | None = None

    def include(self, value: str | None) -> Self:
        self._include = value
        return self

    def params(self, value: str | None) -> Self:
        self._params = value
        return self

    def vals(self, raw_js_str: str | None = None, **kwargs: Any) -> Self:
        if raw_js_str is not None:
            self._vals = raw_js_str
        else:
            if not isinstance(self._vals, dict):
                self._vals = {}
            self._vals.update(kwargs)
        return self

    def headers(
        self,
        values: dict[str, Any] | str | None = None,
        **kwargs: Any,
    ) -> Self:
        if values is not None:
            self._headers = values

        if kwargs:
            if not isinstance(self._headers, dict):
                self._headers = {}
            self._headers.update(kwargs)

        return self

    def encoding(self, value: str | None) -> Self:
        self._encoding = value
        return self

    def ext(self, value: str | None) -> Self:
        self._ext = value
        return self

    def clear(self) -> Self:
        self._include = None
        self._params = None
        self._vals = {}
        self._headers = {}
        self._encoding = None
        self._ext = None
        return self

    def to_dict(self) -> dict[str, Any]:
        values = {
            "hx-include": self._include,
            "hx-params": self._params,
            "hx-encoding": self._encoding,
            "hx-ext": self._ext,
        }

        data = {key: value for key, value in values.items() if value is not None}

        if self._vals:
            data["hx-vals"] = (
                self._vals if isinstance(self._vals, str)
                else json.dumps(self._vals)
            )

        if self._headers:
            data["hx-headers"] = (
                self._headers if isinstance(self._headers, str)
                else json.dumps(self._headers)
            )

        return data
