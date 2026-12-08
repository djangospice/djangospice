from .base import ScheduleTypeAdapter


class AdapterRegistry:
    """
    Registry of adapters responsible for dispatching scheduled targets.
    """

    def __init__(self):
        self._adapters: dict[str, ScheduleTypeAdapter] = {}

    def register(self, adapter: ScheduleTypeAdapter, *, replace: bool = False) -> None:

        schedule_type = adapter.schedule_type

        if not schedule_type:
            raise ValueError(
                "Adapter schedule_type cannot be empty."
            )

        if schedule_type in self._adapters and not replace:
            raise ValueError(
                f"An adapter for '{schedule_type}' is already registered."
            )

        self._adapters[schedule_type] = adapter

    def unregister(self, schedule_type: str) -> None:
        self._adapters.pop(schedule_type, None)

    def get(self, schedule_type: str) -> ScheduleTypeAdapter:

        try:
            return self._adapters[schedule_type]
        except KeyError:
            raise LookupError(
                f"No schedule type adapter registered "
                f"for '{schedule_type}'."
            ) from None

    def has(self, schedule_type: str) -> bool:
        return schedule_type in self._adapters

    def kinds(self) -> tuple[str, ...]:
        return tuple(self._adapters.keys())

    def clear(self) -> None:
        self._adapters.clear()