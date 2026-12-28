class DependencyInjectionError(Exception):
    """Base exception for all dependency injection errors."""


class InvalidProvider(DependencyInjectionError):
    """Raised when a provider key or factory is invalid."""


class InvalidComponent(DependencyInjectionError):
    """Raised when a target component cannot be inspected or instantiated."""


class CircularDependencyError(InvalidComponent):
    """Raised when a circular dependency chain is detected during resolution."""


class DependencyNotFound(DependencyInjectionError):
    """Raised when a required constructor parameter cannot be resolved."""

    def __init__(self, component: type, parameter: str, annotation: object):
        self.component = component
        self.parameter = parameter
        self.annotation = annotation
        super().__init__(
            f"Could not resolve dependency '{parameter}' "
            f"(annotation: {annotation!r}) for '{component.__name__}'."
        )
