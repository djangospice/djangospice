from typing import Callable, Type

from .method import Method
from .registry import Registry
from .actions import Action, Button, Link


def executable(exec_klass):
    """Register an executable class."""
    Registry.register(exec_klass)
    return exec_klass


def action(
    method: str = "GET",
    *,
    action_class: Type[Action] = Button,
    **attributes,
):
    """Declare an executable action."""

    def decorator(func: Callable):
        return Method(
            func,
            method=method,
            action_class=action_class,
            **attributes,
        )

    return decorator


# -------------------------------------------------------------
# HTTP method decorators
# -------------------------------------------------------------

def get(func=None, **attributes):
    decorator = action("GET", **attributes)
    return decorator(func) if func else decorator


def post(func=None, **attributes):
    decorator = action("POST", **attributes)
    return decorator(func) if func else decorator


def put(func=None, **attributes):
    decorator = action("PUT", **attributes)
    return decorator(func) if func else decorator


def patch(func=None, **attributes):
    decorator = action("PATCH", **attributes)
    return decorator(func) if func else decorator


def delete(func=None, **attributes):
    decorator = action("DELETE", **attributes)
    return decorator(func) if func else decorator


# -------------------------------------------------------------
# Action type decorators
# -------------------------------------------------------------

def button(func=None, **attributes):
    """Declare an HTMX button action."""

    decorator = action(action_class=Button, **attributes)
    return decorator(func) if func else decorator


def link(func=None, **attributes):
    """Declare a normal HTML link action."""

    decorator = action(action_class=Link, **attributes)
    return decorator(func) if func else decorator