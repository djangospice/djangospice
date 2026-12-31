from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable
from functools import update_wrapper
from inspect import Parameter, signature

from .conf import HTTP_METHODS
from .actions import Action, Button


class Attributes:
    """Attribute-accessible attributes for a Method."""

    __slots__ = ("_data",)

    def __init__(self, **attributes: Any) -> None:
        object.__setattr__(self, "_data", deepcopy(attributes))

    def __getattr__(self, name: str) -> Any:
        try:
            return self._data[name]
        except KeyError:
            raise AttributeError(
                f"{type(self).__name__!s} has no attribute {name!r}"
            ) from None

    def __setattr__(self, name: str, value: Any) -> None:
        self._data[name] = value

    def __delattr__(self, name: str) -> None:
        try:
            del self._data[name]
        except KeyError:
            raise AttributeError(name) from None

    def __getitem__(self, name: str) -> Any:
        return self._data[name]

    def __setitem__(self, name: str, value: Any) -> None:
        self._data[name] = value

    def __contains__(self, name: str) -> bool:
        return name in self._data

    def get(self, name: str, default: Any = None) -> Any:
        return self._data.get(name, default)

    def to_dict(self) -> dict[str, Any]:
        return deepcopy(self._data)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._data!r})"


class Method:
    """A class method bound to one HTTP method."""

    def __init__(
        self,
        func: Callable | None = None,
        *,
        method: str = "GET",
        action_class: type[Action] = Button,
        **attributes: Any,
    ) -> None:
        self.func: Callable | None = None
        self.name: str | None = None
        self.method = method.upper()

        if self.method not in HTTP_METHODS:
            raise ValueError(
                f"Unsupported HTTP method: {self.method}"
            )

        if not isinstance(action_class, type) or not issubclass(
            action_class, Action
        ):
            raise TypeError(
                "action_class must be a subclass of Action."
            )

        self.action_class = action_class
        self.attributes = Attributes(**attributes)

        if func is not None:
            self._set_function(func)

    def _set_function(self, func: Callable) -> None:
        if not callable(func):
            raise TypeError("Method requires a callable.")

        self.func = func
        update_wrapper(self, func)

    def __call__(self, func: Callable) -> Method:
        self._set_function(func)
        return self

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    def __get__(self, instance, owner=None):
        if instance is None:
            return self

        return instance.get_method_url(self.name)

    def can_execute(self, executable: Any) -> bool:
        return getattr(executable, "__executable__", False)

    def execute(
        self,
        executable: Any,
        request: Any,
        *args: Any,
        **kwargs: Any,
    ):
        from django.http import HttpResponseNotAllowed

        if not self.can_execute(executable):
            return

        if request.method.upper() != self.method:
            return HttpResponseNotAllowed([self.method])

        if self.func is None:
            raise RuntimeError(
                f"Method '{self.name}' has no function."
            )

        parameters = list(signature(self.func).parameters.values())

        request_parameter = next(
            (
                parameter
                for parameter in parameters
                if parameter.name == "request"
            ),
            None,
        )

        if request_parameter is not None:
            if request_parameter.kind == Parameter.POSITIONAL_ONLY:
                return self.func(
                    executable, request, *args, **kwargs
                )

            if parameters.index(request_parameter) == 1:
                return self.func(
                    executable, request, *args, **kwargs
                )

            return self.func(
                executable, *args, request=request, **kwargs
            )

        return self.func(executable, *args, **kwargs)