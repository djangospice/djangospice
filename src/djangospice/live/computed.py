
from __future__ import annotations

from functools import update_wrapper
from typing import Any, Callable, Generic, TypeVar, cast


T = TypeVar("T")


class Computed(Generic[T]):
    """
    Descriptor for a computed Live component property.

    Computed properties derive their values from component state.
    They are not independently stored or hydrated.

    Example:

        class Counter(LiveComponent):
            count = LiveInteger(0)

            @computed
            def doubled(self):
                return self.count * 2
    """

    def __init__(self, func: Callable[[Any], T], *, cache: bool = True):
        self.func = func
        self.cache = cache
        self.name = func.__name__
        self.__doc__ = func.__doc__

        update_wrapper(self, func)

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    def __get__(self, instance: Any, owner: type | None = None) -> T | Computed[T]:
        if instance is None:
            return self

        if not self.cache:
            return self.func(instance)

        cache = instance.__dict__.setdefault(
            "_live_computed_cache",
            {},
        )

        if self.name not in cache:
            cache[self.name] = self.func(instance)

        return cast(T, cache[self.name])

    def __set__(self, instance: Any, value: Any) -> None:
        raise AttributeError(
            f"Computed property '{self.name}' is read-only."
        )

    def __delete__(self, instance: Any) -> None:
        cache = instance.__dict__.get(
            "_live_computed_cache",
            {},
        )
        cache.pop(self.name, None)

    def invalidate(self, instance: Any) -> None:
        """Invalidate this computed property's cached value."""
        cache = instance.__dict__.get(
            "_live_computed_cache",
            {},
        )
        cache.pop(self.name, None)



def get_computed(component_class: type) -> dict[str, Computed]:
    """
    Discover computed properties across the component MRO.

    Subclasses can override inherited computed properties.
    """
    properties: dict[str, Computed] = {}

    for cls in reversed(component_class.__mro__):
        for name, value in vars(cls).items():
            if isinstance(value, Computed):
                properties[name] = value
            elif name in properties:
                properties.pop(name)

    return properties


def invalidate_computed(component: Any, name: str | None = None) -> None:
    """
    Invalidate cached computed properties.

    With no name, all computed properties are invalidated.
    """
    cache = component.__dict__.get(
        "_live_computed_cache",
        {},
    )

    if name is None:
        cache.clear()
        return

    property_descriptor = get_computed(type(component)).get(name)

    if property_descriptor is not None:
        property_descriptor.invalidate(component)


def evaluate_computed(component: Any) -> dict[str, Any]:
    """Evaluate all computed properties for rendering."""
    return {
        name: getattr(component, name)
        for name in get_computed(type(component))
    }
