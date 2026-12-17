
from __future__ import annotations

import importlib
import inspect
import logging
import pkgutil
import threading

from collections.abc import Callable
from types import ModuleType
from typing import TypeVar

from django.apps import apps

logger = logging.getLogger(__name__)

T = TypeVar("T")


class Module:
    """
    Discovers Python modules from installed Django applications.

    Supports both module files and package directories:

        app.widgets.py
        app.widgets/
            __init__.py
            counter.py
            chart.py

    Discovered modules can optionally be inspected for classes
    and passed to a callback.
    """

    _discovered: set[tuple[str, type | None, bool]] = set()
    _lock = threading.RLock()

    @classmethod
    def _import(cls, module_name: str) -> ModuleType | None:
        """
        Import a module, ignoring only genuinely missing modules.
        """
        try:
            return importlib.import_module(module_name)

        except ModuleNotFoundError as ex:
            if ex.name == module_name:
                return None
            raise

        except Exception:
            logger.exception(
                "Failed importing '%s'.",
                module_name,
            )
            raise

    @classmethod
    def _get_modules(cls, module_name: str) -> list[ModuleType]:
        """
        Import a module or recursively discover modules inside a package.
        """
        imported = cls._import(module_name)

        if imported is None:
            return []

        discovered = [imported]

        # A normal Python module has no __path__.
        # Packages expose __path__.
        paths = getattr(imported, "__path__", None)

        if paths is None:
            return discovered

        for info in pkgutil.walk_packages(
            paths,
            prefix=f"{module_name}.",
        ):
            submodule = cls._import(info.name)

            if submodule is not None:
                discovered.append(submodule)

        return discovered

    @classmethod
    def _inspect(
        cls,
        module: ModuleType,
        base_class: type | None,
        callback: Callable[[type], None],
    ) -> None:
        """
        Inspect a module for eligible classes.
        """
        for _, obj in inspect.getmembers(module, inspect.isclass):

            if obj.__module__ != module.__name__:
                continue

            if base_class is not None:
                if obj is base_class:
                    continue

                if not issubclass(obj, base_class):
                    continue

            if inspect.isabstract(obj):
                continue

            callback(obj)

    @classmethod
    def discover(
        cls,
        module: str,
        callback: Callable[[type], None] | None = None,
        base_class: type[T] | None = None,
    ) -> None:
        """
        Discover modules and optionally inspect their classes.

        Args:
            module:
                Module or package name relative to installed apps.

            callback:
                Optional callback invoked for each discovered class.

            base_class:
                Optional class used to filter discovered classes.
        """
        key = (module, base_class, callback is not None)

        if key in cls._discovered:
            return

        with cls._lock:

            if key in cls._discovered:
                return

            for app in apps.get_app_configs():

                module_name = f"{app.name}.{module}"

                try:
                    modules = cls._get_modules(module_name)

                    for imported in modules:
                        if callback is not None:
                            cls._inspect(
                                imported,
                                base_class,
                                callback,
                            )

                except Exception:
                    logger.exception(
                        "Failed discovering '%s'.",
                        module_name,
                    )
                    raise

            cls._discovered.add(key)

    @classmethod
    def get_modules(cls, module: str) -> list[ModuleType]:
        """
        Return all discovered modules from installed Django applications.
        """
        discovered = []

        for app in apps.get_app_configs():
            module_name = f"{app.name}.{module}"
            discovered.extend(cls._get_modules(module_name))

        return discovered

    @classmethod
    def reset(cls) -> None:
        """
        Reset discovery cache.
        """
        with cls._lock:
            cls._discovered.clear()
