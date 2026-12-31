from __future__ import annotations

from typing import Any, Self


class AttributeGroup:
    """Base class for composable HTML attribute groups."""

    def to_dict(self) -> dict[str, Any]:
        raise NotImplementedError

    def clear(self) -> Self:
        raise NotImplementedError

    def __bool__(self) -> bool:
        return bool(self.to_dict())
