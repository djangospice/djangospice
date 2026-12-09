from __future__ import annotations

from dataclasses import dataclass

from djangospice.core.serializable import Serializable


@dataclass(frozen=True, slots=True)
class Dependency(Serializable):
    key: str
    version_specifier: str = ""
    optional: bool = False

    def __post_init__(self) -> None:
        if not self.key.strip():
            raise ValueError("Dependency key cannot be empty.")
