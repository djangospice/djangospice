from __future__ import annotations

from typing import Any


class ValidationErrors:
    """Manage validation errors for a Live component."""

    def __init__(
        self,
        errors: dict[str, list[str]] | None = None,
    ) -> None:
        self._errors: dict[str, list[str]] = {}

        if errors:
            self.set(errors)

    def add(self, field: str, message: Any) -> None:
        self._errors.setdefault(field, []).append(str(message))

    def set(self, errors: dict[str, list[str]]) -> None:
        self.clear()

        for field, messages in errors.items():
            for message in messages:
                self.add(field, message)

    def set_from_form(self, form) -> None:
        self.clear()

        for field, errors in form.errors.items():
            for message in errors:
                self.add(field, message)

    def clear(self, field: str | None = None) -> None:
        if field is None:
            self._errors.clear()
        else:
            self._errors.pop(field, None)

    def has(self, field: str | None = None) -> bool:
        if field is None:
            return bool(self._errors)

        return bool(self._errors.get(field))

    def get(self, field: str) -> list[str]:
        return list(self._errors.get(field, []))

    def all(self) -> dict[str, list[str]]:
        return {
            field: list(messages)
            for field, messages in self._errors.items()
        }

    def first(self, field: str) -> str | None:
        messages = self.get(field)
        return messages[0] if messages else None

    def as_dict(self) -> dict[str, list[str]]:
        return self.all()

    def __bool__(self) -> bool:
        return self.has()

    def __contains__(self, field: str) -> bool:
        return self.has(field)

    def __getitem__(self, field: str) -> list[str]:
        return self.get(field)

    def __iter__(self):
        return iter(self._errors)

    def __len__(self) -> int:
        return len(self._errors)
