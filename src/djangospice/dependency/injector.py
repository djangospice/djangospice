import inspect
from collections.abc import Mapping, Sequence, Set
from threading import RLock
from typing import (
    Annotated,
    Any,
    Union,
    get_args,
    get_origin,
    get_type_hints,
)

from .exceptions import (
    DependencyNotFound,
    InvalidComponent,
    InvalidProvider,
)


_MISSING = object()


class DependencyInjector:
    """
    Global dependency injection service.

    Providers are registered globally, while context is supplied separately
    for every instantiation.

    Provider precedence:
        1. Provider registered by parameter name.
        2. Provider registered by type.
        3. Context value by parameter name.
        4. Context value by type.
    """

    def __init__(self):
        self._providers = {}
        self._lock = RLock()

    # ---------------------------------------------------------
    # Provider registration
    # ---------------------------------------------------------

    def register(self, dependency, provider):
        """
        Register a provider by dependency name or type.

        Callable providers receive the current context:

            injector.register(
                StudentRepository,
                lambda context: StudentRepository(
                    database=context.database
                ),
            )
        """
        self._validate_dependency_key(dependency)

        if not callable(provider):
            raise InvalidProvider(
                "Providers must be callable. "
                "Use register_instance() to register an existing object."
            )

        with self._lock:
            self._providers[dependency] = provider

        return self

    def register_instance(self, dependency, instance):
        """Register an already-created dependency instance."""

        self._validate_dependency_key(dependency)

        with self._lock:
            self._providers[dependency] = lambda context: instance

        return self

    def unregister(self, dependency):
        """Remove a provider registration."""

        with self._lock:
            self._providers.pop(dependency, None)

        return self

    def clear(self):
        """Remove all registered providers."""

        with self._lock:
            self._providers.clear()

        return self

    @staticmethod
    def _validate_dependency_key(dependency):
        if not isinstance(dependency, (str, type)):
            raise InvalidProvider(
                "A dependency key must be a string or a Python type."
            )

    # ---------------------------------------------------------
    # Public instantiation API
    # ---------------------------------------------------------

    def instantiate(self, component_class, context=None):
        """Instantiate a class by resolving its constructor arguments."""

        if not inspect.isclass(component_class):
            raise InvalidComponent(
                f"Expected a class, got {type(component_class).__name__}."
            )

        context = context or {}
        context_values = self._get_context_values(context)

        with self._lock:
            providers = self._providers.copy()

        signature = inspect.signature(component_class)
        type_hints = self._get_type_hints(component_class)

        kwargs = {}

        for name, parameter in signature.parameters.items():

            if parameter.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue

            annotation = type_hints.get(name, parameter.annotation)

            value = self._resolve(
                name=name,
                annotation=annotation,
                context=context,
                context_values=context_values,
                providers=providers,
            )

            if value is _MISSING:
                if parameter.default is not inspect.Parameter.empty:
                    continue

                raise DependencyNotFound(
                    component=component_class,
                    parameter=name,
                    annotation=annotation,
                )

            if parameter.kind == inspect.Parameter.POSITIONAL_ONLY:
                raise InvalidComponent(
                    f"Positional-only constructor parameter '{name}' "
                    f"is not supported by the dependency injector."
                )

            kwargs[name] = value

        return component_class(**kwargs)

    def instantiate_many(self, component_classes, context=None):
        """Instantiate multiple component classes using one context."""

        return tuple(
            self.instantiate(component_class, context=context)
            for component_class in component_classes
        )

    # ---------------------------------------------------------
    # Context handling
    # ---------------------------------------------------------

    @staticmethod
    def _get_context_values(context):
        if context is None:
            return {}

        if isinstance(context, Mapping):
            return dict(context)

        try:
            return vars(context).copy()
        except TypeError:
            return {}

    # ---------------------------------------------------------
    # Type hints
    # ---------------------------------------------------------

    @staticmethod
    def _get_type_hints(component_class):
        try:
            return get_type_hints(
                component_class.__init__,
                include_extras=True,
            )
        except (NameError, TypeError) as exc:
            raise InvalidComponent(
                f"Could not resolve type hints for "
                f"'{component_class.__name__}': {exc}"
            ) from exc

    # ---------------------------------------------------------
    # Dependency resolution
    # ---------------------------------------------------------

    def _resolve(
        self,
        name,
        annotation,
        context,
        context_values,
        providers,
    ):
        # Annotated[Dependency, ...] resolves as Dependency.
        if get_origin(annotation) is Annotated:
            annotation = get_args(annotation)[0]

        # 1. Provider registered by parameter name.
        value = self._resolve_provider(name, context, providers)

        if value is not _MISSING:
            return value

        # 2. Provider registered by type.
        if isinstance(annotation, type):
            value = self._resolve_provider(
                annotation,
                context,
                providers,
            )

            if value is not _MISSING:
                return value

        # 3. Context value registered by parameter name.
        if name in context_values:
            return context_values[name]

        # 4. Context value registered by type.
        value = self._resolve_from_context_type(
            annotation,
            context_values,
        )

        if value is not _MISSING:
            return value

        # 5. Resolve supported generic types.
        return self._resolve_generic(
            annotation,
            context_values,
        )

    @staticmethod
    def _resolve_provider(key, context, providers):
        provider = providers.get(key, _MISSING)

        if provider is _MISSING:
            return _MISSING

        return provider(context)

    @staticmethod
    def _resolve_from_context_type(annotation, context_values):
        if not isinstance(annotation, type):
            return _MISSING

        matches = [
            value
            for value in context_values.values()
            if isinstance(value, annotation)
        ]

        if len(matches) == 1:
            return matches[0]

        if len(matches) > 1:
            raise InvalidComponent(
                f"Multiple context values match dependency "
                f"type '{annotation.__name__}'. "
                "Supply the dependency by parameter name."
            )

        return _MISSING

    # ---------------------------------------------------------
    # Generic dependency resolution
    # ---------------------------------------------------------

    def _resolve_generic(self, annotation, context_values):
        origin = get_origin(annotation)
        args = get_args(annotation)

        if origin is None:
            return _MISSING

        # Optional[T] and Union[T, None].
        if origin is Union or str(origin) == "types.UnionType":
            matches = []

            for option in args:
                if option is type(None):
                    continue

                value = self._resolve(
                    name="",
                    annotation=option,
                    context=None,
                    context_values=context_values,
                    providers={},
                )

                if value is not _MISSING and not any(
                    value is existing for existing in matches
                ):
                    matches.append(value)

            if len(matches) == 1:
                return matches[0]

            if len(matches) > 1:
                raise InvalidComponent(
                    f"Ambiguous union dependency: {annotation!r}."
                )

            return _MISSING

        # list[T], set[T], Sequence[T], etc.
        if origin in (list, set, frozenset, tuple, Sequence, Set):
            if not args:
                return _MISSING

            # tuple[T1, T2]
            if origin is tuple and len(args) > 1 and args[-1] is not Ellipsis:
                values = []

                for item_type in args:
                    value = self._resolve_from_context_type(
                        item_type,
                        context_values,
                    )

                    if value is _MISSING:
                        return _MISSING

                    values.append(value)

                return tuple(values)

            item_type = args[0]

            matches = self._get_matching_context_values(
                item_type,
                context_values,
            )

            if not matches:
                return _MISSING

            if origin is tuple:
                return tuple(matches)

            if origin is set:
                return set(matches)

            if origin is frozenset:
                return frozenset(matches)

            return list(matches)

        # dict[str, T] and Mapping[str, T].
        if origin in (dict, Mapping):
            if len(args) != 2:
                return _MISSING

            key_type, value_type = args

            if key_type is not str:
                return _MISSING

            matches = {
                key: value
                for key, value in context_values.items()
                if self._matches_type(value, value_type)
            }

            return matches if matches else _MISSING

        return _MISSING

    @classmethod
    def _get_matching_context_values(cls, annotation, context_values):
        if not isinstance(annotation, type):
            return []

        return [
            value
            for value in context_values.values()
            if cls._matches_type(value, annotation)
        ]

    @staticmethod
    def _matches_type(value, annotation):
        if annotation is Any:
            return True

        if isinstance(annotation, type):
            return isinstance(value, annotation)

        return False


# Djangospice-wide injector.
injector = DependencyInjector()