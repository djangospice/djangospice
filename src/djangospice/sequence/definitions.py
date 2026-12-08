from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class SequenceDefinition:
    """
    Immutable logical definition of a Djangospice sequence.

    A definition describes how a sequence behaves independently
    of the database connection where it is stored or allocated.
    """

    name: str
    start: int = 1
    increment: int = 1
    min_value: int = 1
    max_value: Optional[int] = None
    cycle: bool = False
    cache: int = 1
    backend: str = "auto"
    scope: Optional[str] = None

    NAME_MAX_LENGTH = 150
    SCOPE_MAX_LENGTH = 100
    KEY_MAX_LENGTH = 255

    SUPPORTED_BACKENDS = {
        "auto",
        "native",
        "counter",
    }

    def __post_init__(self):
        self._normalize_strings()
        self._validate_name()
        self._validate_scope()
        self._validate_integer("start", self.start)
        self._validate_integer("increment", self.increment)
        self._validate_integer("min_value", self.min_value)
        self._validate_integer("cache", self.cache)

        if self.max_value is not None:
            self._validate_integer("max_value", self.max_value)

        if self.start < self.min_value:
            raise ValueError(
                "start cannot be less than min_value."
            )

        if (
            self.max_value is not None
            and self.max_value < self.start
        ):
            raise ValueError(
                "max_value cannot be less than start."
            )

        if (
            self.max_value is not None
            and self.max_value < self.min_value
        ):
            raise ValueError(
                "max_value cannot be less than min_value."
            )

        if not isinstance(self.cycle, bool):
            raise ValueError("cycle must be a boolean.")

        if self.backend not in self.SUPPORTED_BACKENDS:
            raise ValueError(
                f"Unsupported sequence backend: {self.backend}."
            )

    def _normalize_strings(self):
        if not isinstance(self.name, str):
            raise ValueError("Sequence name must be a string.")

        object.__setattr__(self, "name", self.name.strip())

        if self.scope is not None:
            if not isinstance(self.scope, str):
                raise ValueError("Sequence scope must be a string.")

            normalized_scope = self.scope.strip()

            object.__setattr__(
                self,
                "scope",
                normalized_scope or None,
            )

        if not isinstance(self.backend, str):
            raise ValueError("Backend must be a string.")

        object.__setattr__(
            self,
            "backend",
            self.backend.strip().lower(),
        )

    @staticmethod
    def _validate_integer(field, value):
        """
        Reject booleans as well as non-integer values.

        Python considers bool a subclass of int, so an explicit
        type check is necessary.
        """
        if type(value) is not int:
            raise ValueError(
                f"{field} must be an integer."
            )

        if value < 1:
            raise ValueError(
                f"{field} must be greater than zero."
            )

    def _validate_name(self):
        if not self.name:
            raise ValueError("Sequence name cannot be empty.")

        if len(self.name) > self.NAME_MAX_LENGTH:
            raise ValueError(
                f"Sequence name cannot exceed "
                f"{self.NAME_MAX_LENGTH} characters."
            )

        if ":" in self.name:
            raise ValueError(
                "Sequence name cannot contain ':'."
            )

    def _validate_scope(self):
        if self.scope is None:
            return

        if len(self.scope) > self.SCOPE_MAX_LENGTH:
            raise ValueError(
                f"Sequence scope cannot exceed "
                f"{self.SCOPE_MAX_LENGTH} characters."
            )

        if ":" in self.scope:
            raise ValueError(
                "Sequence scope cannot contain ':'."
            )

    @property
    def key(self):
        """
        Return the logical identity of this sequence.

        Examples:
            student_number
            2026:invoice_number
        """
        if self.scope:
            return f"{self.scope}:{self.name}"

        return self.name

    @property
    def is_scoped(self):
        return self.scope is not None

    def to_dict(self):
        return {
            "name": self.name,
            "scope": self.scope,
            "start": self.start,
            "increment": self.increment,
            "min_value": self.min_value,
            "max_value": self.max_value,
            "cycle": self.cycle,
            "cache": self.cache,
            "backend": self.backend,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(**data)

    def matches(self, other):
        """
        Compare the complete logical configuration.
        """
        return (
            isinstance(other, SequenceDefinition)
            and self.to_dict() == other.to_dict()
        )
