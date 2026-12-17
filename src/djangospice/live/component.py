
from __future__ import annotations

from collections.abc import Mapping
from contextlib import contextmanager
from typing import Any, ClassVar, Iterator
from djangospice.html.component import Component
from djangospice.exec.executable import Executable
from djangospice.utils import safe_reverse

from .props import LiveState

from .state import (
    get_states,
    hydrate_state,
    serialize_state,
)
from .computed import (
    evaluate_computed,
    get_computed,
    invalidate_computed,
)

from .apps import namespace


class LiveComponent(Executable, Component):
    """
    Base executable for reactive Djangospice Live components.

    LiveComponent extends the existing Djangospice Executable
    architecture with reactive state management and component
    lifecycle hooks.

    State is declared using typed State descriptors:

        class Counter(LiveComponent):
            count = LiveInteger(0)
            name = LiveChar("")

    State values are isolated per instance and can be serialized
    into a signed Live snapshot.

    """

    __live_component__: ClassVar[bool] = True
    namespace = namespace
    state_exclude: ClassVar[frozenset[str]] = frozenset()
    snapshot_max_age: ClassVar[int] = 3600
    strict_state: ClassVar[bool] = False
    

    def __init__(self, *args, **kwargs: Any):
        super().__init__(*args, **kwargs)

        self._live_state_dirty: set[str] = set()
        self._live_state_initializing = True
        self._live_state_hydrating = False
        
        self._live_state_suppress_updates = 0
        self._live_state_previous: dict[str, Any] = {}

        self.initialize_state()

        self._live_state_initializing = False
        self._live_state_dirty.clear()

        self._live_snapshot_restored = False


    def bootstrap(self):
        self.initialize()
        self.configure()
        self.authorize()
        self.mount()
        self.boot()

    # ------------------------------------------------------------------
    # State discovery
    # ------------------------------------------------------------------

    def get_computed(self) -> dict[str, Any]:
        """Evaluate all computed properties."""
        return evaluate_computed(self)

    @classmethod
    def get_computed_properties(cls) -> dict[str, Any]:
        """Return all computed property descriptors."""
        return get_computed(cls)

    @classmethod
    def get_state_definitions(cls) -> dict[str, LiveState]:
        """Return declared state descriptors across the class hierarchy."""
        return get_states(cls)

    @classmethod
    def get_state_names(cls) -> tuple[str, ...]:
        """Return the names of declared state variables."""
        return tuple(cls.get_state_definitions())

    def initialize_state(self) -> None:
        """Materialize all declared state values for this instance."""
        for name in self.get_state_names():
            getattr(self, name)

    # ------------------------------------------------------------------
    # State access
    # ------------------------------------------------------------------

    def has_state(self, name: str) -> bool:
        """Check whether a state variable is declared."""
        return name in self.get_state_definitions()

    def get_state_value(self, name: str) -> Any:
        """Get the current value of a declared state variable."""
        if not self.has_state(name):
            raise AttributeError(
                f"{type(self).__name__} has no state variable '{name}'."
            )

        return getattr(self, name)

    def get_state(self) -> dict[str, Any]:
        """Return current state values as Python objects."""
        return {
            name: getattr(self, name)
            for name in self.get_state_names()
        }

    def set_state(self, name: str, value: Any) -> None:
        """Update a declared state variable."""
        if not self.has_state(name):
            raise AttributeError(
                f"{type(self).__name__} has no state variable '{name}'."
            )

        setattr(self, name, value)

    def fill(self, values: Mapping[str, Any], *, strict: bool | None = None ) -> LiveComponent:
        """
        Assign multiple state values.

        Unknown fields are ignored by default. Set strict=True
        to reject undeclared state variables.
        """
        if not isinstance(values, Mapping):
            raise TypeError("State values must be a mapping.")

        strict = self.strict_state if strict is None else strict
        definitions = self.get_state_definitions()

        unknown = set(values) - set(definitions)

        if strict and unknown:
            raise AttributeError(
                f"Unknown state variables: {', '.join(sorted(unknown))}."
            )

        for name, value in values.items():
            if name in definitions:
                setattr(self, name, value)

        return self

    # ------------------------------------------------------------------
    # State lifecycle
    # ------------------------------------------------------------------

    def reset_state(self, *names: str) -> LiveComponent:
        """
        Reset selected state variables to their declared defaults.

        With no arguments, all state variables are reset.
        """
        definitions = self.get_state_definitions()
        selected = names or tuple(definitions)

        unknown = set(selected) - set(definitions)

        if unknown:
            raise AttributeError(
                f"Unknown state variables: {', '.join(sorted(unknown))}."
            )

        with self.suppress_state_updates():
            for name in selected:
                setattr(self, name, definitions[name].get_default())

        self._live_state_dirty.update(selected)

        for name in selected:
            self.updated(name, getattr(self, name))

        return self

    def dehydrate(self) -> dict[str, Any]:
        """Serialize component state for a Live snapshot."""
        return serialize_state(
            self,
            exclude=self.state_exclude,
        )

    def hydrate(self, data: Mapping[str, Any], *, strict: bool = False) -> LiveComponent:
        """
        Restore declared state from serialized data.

        Unknown and excluded fields are ignored unless strict=True.
        """
        if not isinstance(data, Mapping):
            raise TypeError("Hydrated state must be a mapping.")

        definitions = self.get_state_definitions()
        excluded = set(self.state_exclude)

        unknown = set(data) - set(definitions) - excluded

        if strict and unknown:
            raise ValueError(
                f"Unknown state variables: {', '.join(sorted(unknown))}."
            )

        self._live_state_hydrating = True

        try:
            with self.suppress_state_updates():
                hydrate_state(
                    self,
                    data,
                    exclude=self.state_exclude,
                )
        finally:
            self._live_state_hydrating = False

        self._live_state_dirty.clear()
        invalidate_computed(self)

        return self

    # ------------------------------------------------------------------
    # Change tracking
    # ------------------------------------------------------------------

    @property
    def dirty_state(self) -> frozenset[str]:
        """Return the names of modified state variables."""
        return frozenset(self._live_state_dirty)

    @property
    def has_dirty_state(self) -> bool:
        """Check whether any state variable has changed."""
        return bool(self._live_state_dirty)

    def is_dirty(self, name: str | None = None) -> bool:
        """Check whether a particular state variable has changed."""
        if name is None:
            return self.has_dirty_state

        return name in self._live_state_dirty

    def mark_clean(self, *names: str) -> None:
        """Clear dirty tracking for selected state variables or all state."""
        if not names:
            self._live_state_dirty.clear()
            return

        self._live_state_dirty.difference_update(names)

    def state_changed( self, name: str, old_value: Any, new_value: Any) -> None:
        """Called by state descriptors when a value changes."""
        if (
            self._live_state_initializing
            or self._live_state_hydrating
            or self._live_state_suppress_updates
        ):
            return

        if name not in self.get_state_definitions():
            return

        self._live_state_previous[name] = old_value
        self._live_state_dirty.add(name)

        invalidate_computed(self)

        self.updated(name, new_value)

    @contextmanager
    def suppress_state_updates(self) -> Iterator[None]:
        """Temporarily suppress reactive state update callbacks."""
        self._live_state_suppress_updates += 1

        try:
            yield
        finally:
            self._live_state_suppress_updates -= 1

    # ------------------------------------------------------------------
    # Component lifecycle
    # ------------------------------------------------------------------

    def boot(self) -> None:
        """
        Called when the component is initialized by the Live runtime.

        Override this method for component initialization.
        """

    def mount(self, **kwargs: Any) -> None:
        """
        Called when the component is initially mounted.

        Override this method to initialize component-specific data.
        """

    def updated(self, name: str, value: Any) -> None:
        """
        Called whenever a declared state variable changes.

        Override this method to react to state updates.

        Example:

            def updated(self, name, value):
                if name == "search":
                    self.page = 1
        """

    def before_render(self) -> None:
        """Called immediately before the component is rendered."""

    def after_render(self) -> None:
        """Called immediately after the component is rendered."""

    # ------------------------------------------------------------------
    # Component metadata lifecycle
    # ------------------------------------------------------------------

    def dehydrate_metadata(self) -> dict[str, Any]:
        """
        Serialize component metadata for a Live snapshot.

        Subclasses can override this to persist runtime metadata
        that should not be exposed as ordinary Live state.
        """
        return {}

    def hydrate_metadata(self, data: Mapping[str, Any]) -> None:
        """
        Restore component metadata from a Live snapshot.

        Subclasses can override this to restore their metadata.
        """
        if not isinstance(data, Mapping):
            raise TypeError("Component metadata must be a mapping.")


    # ------------------------------------------------------------------
    # Executable integration
    # ------------------------------------------------------------------

    def get_live_actions(self):
        """Return actions provided by the existing Executable system."""
        return self.get_actions()

  
    # ------------------------------------------------------------------
    # Rendering context
    # ------------------------------------------------------------------

    def get_live_context(self) -> dict[str, Any]:
        """
        Build the rendering context required by this component.

        Declared state variables are automatically exposed as
        top-level template context variables.
        """
        state = self.get_state()

        return {
            **state,
            "component": self,
            "state": state,
            "computed": self.get_computed(),
            "actions": self.get_live_actions(),
        }

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Return component rendering context."""
        context = self.get_live_context()
        context.update(kwargs)
        return context
    
    def dispatch_url(self) -> str:
        """Return the Live component interaction URL."""
        return safe_reverse(
            view_name="live_view",
            app_name=self.namespace,
            kwargs={
                "app_name": self.identity.app_name,
                "class_name": self.identity.class_name,
            },
        )
