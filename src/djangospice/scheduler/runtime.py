from __future__ import annotations

from threading import RLock

from .adapters import CallableAdapter
from .adapters import CommandAdapter
from .adapters import JobAdapter
from .adapters import AdapterRegistry
from .dispatcher import SchedulerDispatcher
from .discovery import ScheduleDiscovery
from .registry import ScheduleRegistry


_lock = RLock()

_schedule_registry: ScheduleRegistry | None = None
_adapter_registry: AdapterRegistry | None = None
_scheduler_dispatcher: SchedulerDispatcher | None = None
_schedule_discovery: ScheduleDiscovery | None = None

_initialized = False


def get_schedule_registry() -> ScheduleRegistry:
    """Return the process-wide schedule registry."""

    global _schedule_registry

    with _lock:
        if _schedule_registry is None:
            _schedule_registry = ScheduleRegistry()

        return _schedule_registry


def get_adapter_registry() -> AdapterRegistry:
    """Return the process-wide schedule type adapter registry."""

    global _adapter_registry

    with _lock:
        if _adapter_registry is None:
            registry = AdapterRegistry()

            registry.register(JobAdapter())
            registry.register(CommandAdapter())
            registry.register(CallableAdapter())

            _adapter_registry = registry

        return _adapter_registry


def get_schedule_discovery() -> ScheduleDiscovery:
    """Return the process-wide schedule discovery instance."""

    global _schedule_discovery

    with _lock:
        if _schedule_discovery is None:
            _schedule_discovery = ScheduleDiscovery(
                schedule_registry=get_schedule_registry(),
            )

        return _schedule_discovery


def get_scheduler_dispatcher() -> SchedulerDispatcher:
    """Return the process-wide scheduler dispatcher."""

    global _scheduler_dispatcher

    with _lock:
        if _scheduler_dispatcher is None:
            _scheduler_dispatcher = SchedulerDispatcher(
                registry=get_schedule_registry(),
                adapters=get_adapter_registry(),
            )

        return _scheduler_dispatcher


def initialize_scheduler() -> SchedulerDispatcher:
    """
    Initialize the scheduler runtime and discover application schedules.

    Safe to call multiple times within the same process.
    """

    global _initialized

    with _lock:
        if _initialized:
            return get_scheduler_dispatcher()

        discovery = get_schedule_discovery()
        discovery.discover()

        dispatcher = get_scheduler_dispatcher()

        _initialized = True

        return dispatcher


def reset_scheduler_runtime() -> None:
    """
    Reset all scheduler runtime instances.

    Primarily intended for tests and controlled reinitialization.
    """

    global _schedule_registry
    global _adapter_registry
    global _scheduler_dispatcher
    global _schedule_discovery
    global _initialized

    with _lock:
        _schedule_registry = None
        _adapter_registry = None
        _scheduler_dispatcher = None
        _schedule_discovery = None
        _initialized = False

