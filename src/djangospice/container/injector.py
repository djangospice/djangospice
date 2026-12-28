
import dataclasses
import inspect
import types

from collections.abc import (
    Callable,
    Mapping,
    Sequence,
    Set,
)
from enum import Enum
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
    CircularDependencyError,
    DependencyNotFound,
    InvalidComponent,
    InvalidProvider,
)


_MISSING = object()


class Lifetime(Enum):
    """Defines the lifecycle of a dependency."""

    TRANSIENT = "transient"
    SCOPED = "scoped"
    SINGLETON = "singleton"


class _ProviderRegistration:
    """Internal provider registration."""

    def __init__(
        self,
        factory: Callable[[Any], Any] | type,
        lifetime: Lifetime,
    ):
        self.factory = factory
        self.lifetime = lifetime
        self.singleton_instance = _MISSING
        self.lock = RLock()


class DependencyInjector:
    """
    Dependency injection container.

    Features:
        - Transient, scoped and singleton lifetimes.
        - Recursive constructor injection.
        - Registered factory and class providers.
        - Context-based dependency resolution.
        - Type-based dependency resolution.
        - Generic type support.
        - Circular dependency detection.
        - Thread-safe singleton creation.

    Resolution precedence:
        1. Provider registered by parameter name.
        2. Provider registered by parameter type.
        3. Context value by parameter name.
        4. Context value by parameter type.
        5. Generic dependency resolution.
        6. Recursive auto-wiring.
    """

    def __init__(self, auto_wire: bool = True):
        self._providers: dict[
            str | type,
            _ProviderRegistration,
        ] = {}

        self._lock = RLock()
        self.auto_wire = auto_wire

    # ---------------------------------------------------------
    # Registration
    # ---------------------------------------------------------

    def register(
        self,
        dependency: str | type,
        provider: Callable[[Any], Any],
        lifetime: Lifetime = Lifetime.TRANSIENT,
    ) -> "DependencyInjector":
        """Register a factory provider."""

        self._validate_dependency_key(dependency)
        self._validate_lifetime(lifetime)

        if not callable(provider):
            raise InvalidProvider(
                "Providers must be callable. "
                "Use register_instance() to register an existing object."
            )

        registration = _ProviderRegistration(
            factory=provider,
            lifetime=lifetime,
        )

        with self._lock:
            self._providers[dependency] = registration

        return self

    def register_class(
        self,
        component_class: type,
        dependency: str | type | None = None,
        lifetime: Lifetime = Lifetime.TRANSIENT,
    ) -> "DependencyInjector":
        """Register a class as a dependency provider."""

        if not inspect.isclass(component_class):
            raise InvalidComponent(
                f"Expected a class, got "
                f"'{type(component_class).__name__}'."
            )

        self._validate_lifetime(lifetime)

        key = (
            component_class
            if dependency is None
            else dependency
        )

        self._validate_dependency_key(key)

        registration = _ProviderRegistration(
            factory=component_class,
            lifetime=lifetime,
        )

        with self._lock:
            self._providers[key] = registration

        return self

    def register_instance(
        self,
        dependency: str | type,
        instance: Any,
    ) -> "DependencyInjector":
        """Register an existing object as a singleton."""

        self._validate_dependency_key(dependency)

        registration = _ProviderRegistration(
            factory=lambda context: instance,
            lifetime=Lifetime.SINGLETON,
        )

        registration.singleton_instance = instance

        with self._lock:
            self._providers[dependency] = registration

        return self

    def unregister(
        self,
        dependency: str | type,
    ) -> "DependencyInjector":
        """Remove a registered dependency."""

        self._validate_dependency_key(dependency)

        with self._lock:
            self._providers.pop(dependency, None)

        return self

    def clear(self) -> "DependencyInjector":
        """Remove all registered dependencies."""

        with self._lock:
            self._providers.clear()

        return self

    # ---------------------------------------------------------
    # Validation
    # ---------------------------------------------------------

    @staticmethod
    def _validate_dependency_key(dependency: Any) -> None:
        if not isinstance(dependency, (str, type)):
            raise InvalidProvider(
                "A dependency key must be a string or a Python type."
            )

    @staticmethod
    def _validate_lifetime(lifetime: Lifetime) -> None:
        if not isinstance(lifetime, Lifetime):
            raise InvalidProvider(
                "Lifetime must be a valid Lifetime value."
            )

    # ---------------------------------------------------------
    # Public resolution
    # ---------------------------------------------------------

    def instantiate(
        self,
        component_class: type,
        context: Any = None,
    ) -> Any:
        """
        Instantiate a component and recursively resolve
        its constructor dependencies.

        Each call creates a new scoped cache.
        """

        context_values = self._get_context_values(context)

        with self._lock:
            providers = self._providers.copy()

        scoped_cache = {}
        resolving_stack = []

        return self._instantiate_internal(
            component_class=component_class,
            context=context,
            context_values=context_values,
            providers=providers,
            scoped_cache=scoped_cache,
            resolving_stack=resolving_stack,
        )

    def instantiate_many(
        self,
        component_classes: Sequence[type],
        context: Any = None,
    ) -> tuple[Any, ...]:
        """
        Instantiate multiple components sharing one scoped cache.

        Dependencies with SCOPED lifetime are shared across
        all components created by this call.
        """

        context_values = self._get_context_values(context)

        with self._lock:
            providers = self._providers.copy()

        scoped_cache = {}

        return tuple(
            self._instantiate_internal(
                component_class=component_class,
                context=context,
                context_values=context_values,
                providers=providers,
                scoped_cache=scoped_cache,
                resolving_stack=[],
            )
            for component_class in component_classes
        )

    # ---------------------------------------------------------
    # Component instantiation
    # ---------------------------------------------------------

    def _instantiate_internal(
        self,
        component_class: type,
        context: Any,
        context_values: dict[str, Any],
        providers: dict[str | type, _ProviderRegistration],
        scoped_cache: dict[Any, Any],
        resolving_stack: list[type],
    ) -> Any:

        if not inspect.isclass(component_class):
            raise InvalidComponent(
                f"Expected a class, got "
                f"'{type(component_class).__name__}'."
            )

        if inspect.isabstract(component_class):
            raise InvalidComponent(
                f"Cannot instantiate abstract class "
                f"'{component_class.__name__}'."
            )

        if component_class in resolving_stack:
            cycle = " -> ".join(
                cls.__name__
                for cls in [*resolving_stack, component_class]
            )

            raise CircularDependencyError(
                f"Circular dependency detected: {cycle}"
            )

        resolving_stack.append(component_class)

        try:
            signature = inspect.signature(component_class)
            type_hints = self._get_type_hints(component_class)

            positional_values = []
            keyword_values = {}

            for name, parameter in signature.parameters.items():

                if parameter.kind in (
                    inspect.Parameter.VAR_POSITIONAL,
                    inspect.Parameter.VAR_KEYWORD,
                ):
                    continue

                annotation = type_hints.get(
                    name,
                    parameter.annotation,
                )

                value = self._resolve(
                    name=name,
                    annotation=annotation,
                    context=context,
                    context_values=context_values,
                    providers=providers,
                    scoped_cache=scoped_cache,
                    resolving_stack=resolving_stack,
                )

                if value is _MISSING:

                    if parameter.default is inspect.Parameter.empty:
                        raise DependencyNotFound(
                            component=component_class,
                            parameter=name,
                            annotation=annotation,
                        )

                    if parameter.kind == inspect.Parameter.POSITIONAL_ONLY:
                        positional_values.append(_MISSING)

                    continue

                if parameter.kind == inspect.Parameter.POSITIONAL_ONLY:
                    positional_values.append(value)
                else:
                    keyword_values[name] = value

            # Preserve positional-only argument positions when
            # an earlier optional positional argument is unresolved.
            while positional_values and positional_values[-1] is _MISSING:
                positional_values.pop()

            for index, value in enumerate(positional_values):
                if value is _MISSING:
                    positional_parameters = [
                        parameter
                        for parameter in signature.parameters.values()
                        if parameter.kind == inspect.Parameter.POSITIONAL_ONLY
                    ]

                    positional_values[index] = (
                        positional_parameters[index].default
                    )

            return component_class(
                *positional_values,
                **keyword_values,
            )

        finally:
            resolving_stack.pop()

    # ---------------------------------------------------------
    # Type hints
    # ---------------------------------------------------------

    @staticmethod
    def _get_type_hints(component_class: type) -> dict[str, Any]:

        constructor = component_class.__init__

        if constructor is object.__init__:
            return {}

        try:
            return get_type_hints(
                constructor,
                include_extras=True,
            )

        except (NameError, TypeError) as exc:
            raise InvalidComponent(
                f"Could not resolve type hints for "
                f"'{component_class.__name__}': {exc}"
            ) from exc

    # ---------------------------------------------------------
    # Context extraction
    # ---------------------------------------------------------

    @staticmethod
    def _get_context_values(context: Any) -> dict[str, Any]:

        if context is None:
            return {}

        if isinstance(context, Mapping):
            return dict(context)

        values = {}

        if (
            dataclasses.is_dataclass(context)
            and not isinstance(context, type)
        ):
            values.update({
                field.name: getattr(context, field.name)
                for field in dataclasses.fields(context)
            })

        try:
            values.update(vars(context))
        except TypeError:
            pass

        # Support slots declared on parent classes as well.
        for cls in type(context).__mro__:

            slots = getattr(cls, "__slots__", ())

            if isinstance(slots, str):
                slots = (slots,)

            for slot in slots:

                if slot in ("__dict__", "__weakref__"):
                    continue

                if hasattr(context, slot):
                    values.setdefault(
                        slot,
                        getattr(context, slot),
                    )

        return values

    # ---------------------------------------------------------
    # Dependency resolution
    # ---------------------------------------------------------

    def _resolve(
        self,
        name: str,
        annotation: Any,
        context: Any,
        context_values: dict[str, Any],
        providers: dict[str | type, _ProviderRegistration],
        scoped_cache: dict[Any, Any],
        resolving_stack: list[type],
    ) -> Any:

        # Unwrap Annotated[T, ...].
        if get_origin(annotation) is Annotated:
            annotation = get_args(annotation)[0]

        # 1. Provider registered by parameter name.
        if name:
            value = self._resolve_provider(
                key=name,
                context=context,
                context_values=context_values,
                providers=providers,
                scoped_cache=scoped_cache,
                resolving_stack=resolving_stack,
            )

            if value is not _MISSING:
                return value

        # 2. Provider registered by parameter type.
        if isinstance(annotation, type):
            value = self._resolve_provider(
                key=annotation,
                context=context,
                context_values=context_values,
                providers=providers,
                scoped_cache=scoped_cache,
                resolving_stack=resolving_stack,
            )

            if value is not _MISSING:
                return value

        # 3. Context value by parameter name.
        if name and name in context_values:
            return context_values[name]

        # 4. Context value by type.
        value = self._resolve_from_context_type(
            annotation=annotation,
            context_values=context_values,
        )

        if value is not _MISSING:
            return value

        # 5. Generic dependency resolution.
        value = self._resolve_generic(
            annotation=annotation,
            context=context,
            context_values=context_values,
            providers=providers,
            scoped_cache=scoped_cache,
            resolving_stack=resolving_stack,
        )

        if value is not _MISSING:
            return value

        # 6. Recursive auto-wiring.
        if (
            self.auto_wire
            and isinstance(annotation, type)
            and self._is_auto_wirable_class(annotation)
        ):
            return self._instantiate_internal(
                component_class=annotation,
                context=context,
                context_values=context_values,
                providers=providers,
                scoped_cache=scoped_cache,
                resolving_stack=resolving_stack,
            )

        return _MISSING

    # ---------------------------------------------------------
    # Provider resolution
    # ---------------------------------------------------------

    def _resolve_provider(
        self,
        key: str | type,
        context: Any,
        context_values: dict[str, Any],
        providers: dict[str | type, _ProviderRegistration],
        scoped_cache: dict[Any, Any],
        resolving_stack: list[type],
    ) -> Any:

        registration = providers.get(key, _MISSING)

        if registration is _MISSING:
            return _MISSING

        if registration.lifetime == Lifetime.SINGLETON:

            with registration.lock:

                if registration.singleton_instance is _MISSING:
                    registration.singleton_instance = self._build_provider(
                        registration=registration,
                        context=context,
                        context_values=context_values,
                        providers=providers,
                        scoped_cache=scoped_cache,
                        resolving_stack=resolving_stack,
                    )

                return registration.singleton_instance

        if registration.lifetime == Lifetime.SCOPED:

            if registration in scoped_cache:
                return scoped_cache[registration]

            instance = self._build_provider(
                registration=registration,
                context=context,
                context_values=context_values,
                providers=providers,
                scoped_cache=scoped_cache,
                resolving_stack=resolving_stack,
            )

            scoped_cache[registration] = instance

            return instance

        return self._build_provider(
            registration=registration,
            context=context,
            context_values=context_values,
            providers=providers,
            scoped_cache=scoped_cache,
            resolving_stack=resolving_stack,
        )

    def _build_provider(
        self,
        registration: _ProviderRegistration,
        context: Any,
        context_values: dict[str, Any],
        providers: dict[str | type, _ProviderRegistration],
        scoped_cache: dict[Any, Any],
        resolving_stack: list[type],
    ) -> Any:

        factory = registration.factory

        if inspect.isclass(factory):
            return self._instantiate_internal(
                component_class=factory,
                context=context,
                context_values=context_values,
                providers=providers,
                scoped_cache=scoped_cache,
                resolving_stack=resolving_stack,
            )

        return factory(context)

    # ---------------------------------------------------------
    # Auto-wiring
    # ---------------------------------------------------------

    @staticmethod
    def _is_auto_wirable_class(cls: type) -> bool:

        if cls.__module__ == "builtins":
            return False

        if inspect.isabstract(cls):
            return False

        if getattr(cls, "_is_protocol", False):
            return False

        return True

    # ---------------------------------------------------------
    # Context type resolution
    # ---------------------------------------------------------

    @classmethod
    def _resolve_from_context_type(
        cls,
        annotation: Any,
        context_values: dict[str, Any],
    ) -> Any:

        if not isinstance(annotation, type):
            return _MISSING

        matches = [
            value
            for value in context_values.values()
            if cls._matches_type(value, annotation)
        ]

        if len(matches) == 1:
            return matches[0]

        if len(matches) > 1:
            raise InvalidComponent(
                f"Multiple context values match dependency type "
                f"'{annotation.__name__}'. "
                "Supply the dependency by parameter name."
            )

        return _MISSING

    # ---------------------------------------------------------
    # Generic dependency resolution
    # ---------------------------------------------------------

    def _resolve_generic(
        self,
        annotation: Any,
        context: Any,
        context_values: dict[str, Any],
        providers: dict[str | type, _ProviderRegistration],
        scoped_cache: dict[Any, Any],
        resolving_stack: list[type],
    ) -> Any:

        origin = get_origin(annotation)
        args = get_args(annotation)

        if origin is None:
            return _MISSING

        # Optional[T] and Union[T1, T2, None].
        if origin in (Union, types.UnionType):

            matches = []

            allows_none = type(None) in args

            for option in args:

                if option is type(None):
                    continue

                value = self._resolve(
                    name="",
                    annotation=option,
                    context=context,
                    context_values=context_values,
                    providers=providers,
                    scoped_cache=scoped_cache,
                    resolving_stack=resolving_stack,
                )

                if value is not _MISSING and not any(
                    value is existing
                    for existing in matches
                ):
                    matches.append(value)

            if len(matches) == 1:
                return matches[0]

            if len(matches) > 1:
                raise InvalidComponent(
                    f"Ambiguous union dependency: {annotation!r}."
                )

            if allows_none:
                return None

            return _MISSING

        # list[T], set[T], frozenset[T], tuple[T, ...],
        # Sequence[T] and Set[T].
        if origin in (
            list,
            set,
            frozenset,
            tuple,
            Sequence,
            Set,
        ):

            if not args:
                return _MISSING

            # Fixed-length tuple[T1, T2].
            if (
                origin is tuple
                and len(args) > 1
                and args[-1] is not Ellipsis
            ):

                values = []

                for item_type in args:

                    value = self._resolve_from_context_type(
                        annotation=item_type,
                        context_values=context_values,
                    )

                    if value is _MISSING:
                        return _MISSING

                    values.append(value)

                return tuple(values)

            item_type = args[0]

            matches = self._get_matching_context_values(
                annotation=item_type,
                context_values=context_values,
            )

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

            return matches

        return _MISSING

    # ---------------------------------------------------------
    # Generic helpers
    # ---------------------------------------------------------

    @classmethod
    def _get_matching_context_values(
        cls,
        annotation: Any,
        context_values: dict[str, Any],
    ) -> list[Any]:

        if not isinstance(annotation, type):
            return []

        return [
            value
            for value in context_values.values()
            if cls._matches_type(value, annotation)
        ]

    @staticmethod
    def _matches_type(
        value: Any,
        annotation: Any,
    ) -> bool:

        if annotation is Any:
            return True

        if get_origin(annotation) is Annotated:
            annotation = get_args(annotation)[0]

        origin = get_origin(annotation)

        if origin in (Union, types.UnionType):
            return any(
                DependencyInjector._matches_type(value, option)
                for option in get_args(annotation)
            )

        if origin is not None:

            try:
                if not isinstance(value, origin):
                    return False
            except TypeError:
                return False

            args = get_args(annotation)

            if not args:
                return True

            if origin in (list, set, frozenset):
                return all(
                    DependencyInjector._matches_type(item, args[0])
                    for item in value
                )

            if origin is dict and len(args) == 2:
                return all(
                    DependencyInjector._matches_type(key, args[0])
                    and DependencyInjector._matches_type(item, args[1])
                    for key, item in value.items()
                )

            return True

        if isinstance(annotation, type):

            # bool is a subclass of int in Python.
            if annotation is int and isinstance(value, bool):
                return False

            return isinstance(value, annotation)

        return False


# -------------------------------------------------------------
# Global Djangospice injector
# -------------------------------------------------------------

injector = DependencyInjector()
