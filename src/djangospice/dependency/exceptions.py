class DependencyInjectionError(Exception):
    """Base exception for dependency injection errors."""


class DependencyNotFound(DependencyInjectionError):
    """Raised when a constructor dependency cannot be resolved."""

    def __init__(self, component, parameter, annotation=None):
        self.component = component
        self.parameter = parameter
        self.annotation = annotation

        message = (
            f"Could not resolve dependency '{parameter}' "
            f"for component '{component.__name__}'."
        )

        if annotation is not None:
            message += f" Expected type: {annotation!r}."

        super().__init__(message)


class InvalidProvider(DependencyInjectionError):
    """Raised when a provider registration is invalid."""


class InvalidComponent(DependencyInjectionError):
    """Raised when an object cannot be instantiated as a component."""