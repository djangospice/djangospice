from __future__ import annotations

import logging

from djangospice.package.module import Module

from .exceptions import ScheduleDiscoveryError
from .registry import ScheduleRegistry, registry
from .schedule import Schedule


logger = logging.getLogger(__name__)


class ScheduleDiscovery:
    """
    Discovers scheduling modules from installed Django applications
    and explicitly configured project modules.

    Each discovered module must expose:

        def register(schedule):
            ...
    """

    MODULE_NAME = "schedule"

    def __init__(self, schedule_registry: ScheduleRegistry | None = None):
        self.registry = (
            schedule_registry
            if schedule_registry is not None
            else registry
        )

        self._discovered: set[str] = set()

        self._excluded_modules = {
            Schedule.__module__,
        }


    @staticmethod
    def _namespace_for_module(module_path: str) -> str:

        parent = module_path.rpartition(".")[0]

        if not parent:
            return "project"

        return parent.replace(".", "_")

    def _register_module(self, module, namespace: str) -> tuple:

        register = getattr(module, "register", None)

        if not callable(register):
            raise ScheduleDiscoveryError(f"{module.__name__!r} exists but does not expose register(schedule).")

        schedule = Schedule(namespace=namespace)

        try:
            register(schedule)

            definitions = schedule.definitions()

            self.registry.register_many(definitions)

            return tuple(definitions)

        except Exception as exc:
            raise ScheduleDiscoveryError(
                f"Failed to discover schedules from "
                f"{module.__name__!r}."
            ) from exc

    def discover(self) -> tuple:

        registered = []

        try:
            modules = Module.get_modules(self.MODULE_NAME)

        except Exception as exc:
            raise ScheduleDiscoveryError("Failed discovering application scheduling modules.") from exc

        for module in modules:

            module_path = module.__name__

            if module_path in self._excluded_modules:
                continue

            if module_path in self._discovered:
                continue

            app_label = module_path.split(".", 1)[0]

            definitions = self._register_module(
                module,
                namespace=app_label,
            )

            self._discovered.add(module_path)
            registered.extend(definitions)

        
        return tuple(registered)


