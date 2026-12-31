from __future__ import annotations

import re
from html import escape
from typing import Any, ClassVar

from django.utils.safestring import SafeString, mark_safe


class AttributeRenderer:
    """Render HTML attributes into a safe HTML attribute string."""

    BOOLEAN_ATTRIBUTES: ClassVar[frozenset[str]] = frozenset({
        "allowfullscreen",
        "async",
        "autofocus",
        "autoplay",
        "checked",
        "controls",
        "default",
        "defer",
        "disabled",
        "formnovalidate",
        "hidden",
        "inert",
        "ismap",
        "itemscope",
        "loop",
        "multiple",
        "muted",
        "nomodule",
        "novalidate",
        "open",
        "playsinline",
        "readonly",
        "required",
        "reversed",
        "selected",
    })

    ATTRIBUTE_NAME_PATTERN: ClassVar[re.Pattern[str]] = re.compile(
        r"^[a-zA-Z_:][a-zA-Z0-9:_.-]*$"
    )

    @classmethod
    def render(cls, attributes: dict[str, Any]) -> SafeString:

        parts: list[str] = []

        for name, value in attributes.items():
            if value is None:
                continue

            name = str(name)

            if not cls.ATTRIBUTE_NAME_PATTERN.fullmatch(name):
                raise ValueError(f"Invalid HTML attribute name: {name!r}")

            name = escape(name, quote=True)

            if isinstance(value, bool):
                if name in cls.BOOLEAN_ATTRIBUTES:
                    if value:
                        parts.append(name)
                    continue

                if name.startswith(("hx-", "aria-", "data-")):
                    value = str(value).lower()
                elif value:
                    parts.append(name)
                    continue
                else:
                    continue

            value = escape(str(value), quote=True)

            parts.append(f'{name}="{value}"')

        return mark_safe("\n".join(parts))