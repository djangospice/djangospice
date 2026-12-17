from __future__ import annotations

import json
from typing import Any

from django.http import Http404, JsonResponse

from djangospice.exec.dispatchers import Dispatcher

from .component import LiveComponent
from .exceptions import LiveRequestError
from .renderer import LiveRenderer
from .snapshot import SnapshotManager


class LiveDispatcher(Dispatcher[LiveComponent]):
    """
    Dispatch reactive Live component interactions.

    Supported operations:

    - State updates
    - Component method execution
    - Field validation
    - Combined updates and method execution
    """

    LIVE_HEADER = "HTTP_X_DJANGOSPICE_LIVE"

    def __init__(self, executable: LiveComponent, request: Any, *, action: str | None = None) -> None:
        super().__init__(
            executable,
            request,
            action=action,
        )

        self._payload: dict[str, Any] | None = None

    # ------------------------------------------------------------------
    # Request identification
    # ------------------------------------------------------------------

    def can_dispatch(self) -> bool:
        """Determine whether this is a Live interaction."""

        if not isinstance(self.executable, LiveComponent):
            return False

        if self.request.method.upper() != "POST":
            return False

        if self.request.content_type != "application/json":
            return False

        try:
            return self.get_payload().get("live") is True

        except LiveRequestError:
            return (
                self.request.META.get(self.LIVE_HEADER) == "true"
            )

    # ------------------------------------------------------------------
    # Payload
    # ------------------------------------------------------------------

    def get_payload(self) -> dict[str, Any]:
        """Decode and validate the JSON request body once."""

        if self._payload is not None:
            return self._payload

        body = self.request.body

        if not body:
            raise LiveRequestError(
                "A Live request requires a JSON payload."
            )

        try:
            payload = json.loads(body.decode("utf-8"))

        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LiveRequestError(
                "Invalid Live request payload."
            ) from exc

        if not isinstance(payload, dict):
            raise LiveRequestError(
                "The Live request payload must be an object."
            )

        self._payload = payload

        return payload

    def get_method_name(self, payload: dict[str, Any]) -> str | None:
        """Resolve the requested executable method."""

        name = (
            self.action
            or payload.get("action")
            or payload.get("method")
        )

        if name is None:
            return None

        if not isinstance(name, str) or not name.strip():
            raise LiveRequestError(
                "The Live method name must be a non-empty string."
            )

        return name.strip()

    def get_arguments(self, payload: dict[str, Any] ) -> tuple[list[Any], dict[str, Any]]:
        """Extract and validate method arguments."""

        args = payload.get("params",
            payload.get("args", []),
        )

        kwargs = payload.get("data",
            payload.get("kwargs", []),
        )

        if not isinstance(args, list):
            raise LiveRequestError(
                "Live method arguments must be a list."
            )

        if not isinstance(kwargs, dict):
            raise LiveRequestError(
                "Live method keyword arguments must be an object."
            )

        return args, kwargs

    def get_updates(self, payload: dict[str, Any] ) -> dict[str, Any]:
        """Extract incoming component state updates."""

        updates = payload.get("updates", {})

        if not isinstance(updates, dict):
            raise LiveRequestError(
                "Live state updates must be an object."
            )

        return updates

    def get_validation(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        """Extract and validate a field validation request."""

        validation = payload.get("validate")

        if validation is None:
            return None

        if not isinstance(validation, dict):
            raise LiveRequestError(
                "Live validation must be an object."
            )

        field = validation.get("field")

        if not isinstance(field, str) or not field.strip():
            raise LiveRequestError(
                "A field name is required for Live validation."
            )

        data = validation.get("data")

        if data is not None and not isinstance(data, dict):
            raise LiveRequestError(
                "Live validation data must be an object."
            )

        return {
            "field": field.strip(),
            "data": data,
        }

    # ------------------------------------------------------------------
    # Snapshot
    # ------------------------------------------------------------------

    def restore_component(self, payload: dict[str, Any]) -> None:
        """Restore component state and metadata exactly once."""

        if self.executable._live_snapshot_restored:
            return

        token = payload.get("snapshot")

        if not isinstance(token, str) or not token:
            raise LiveRequestError(
                "A Live snapshot is required."
            )

        SnapshotManager.restore(
            self.executable,
            self.request,
            token,
        )

        self.executable._live_snapshot_restored = True

    def create_snapshot(self) -> str:
        """Create a signed snapshot of the current component."""

        return SnapshotManager.create(
            self.executable,
            self.request,
        )

    # ------------------------------------------------------------------
    # State updates
    # ------------------------------------------------------------------

    def apply_updates(self, updates: dict[str, Any]) -> None:
        """Apply client-side updates to component state."""

        if not updates:
            return

        self.executable.fill(updates)

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate_field(self, validation: dict[str, Any]) -> dict[str, Any]:
        """Validate a component form field."""

        validator = getattr(
            self.executable,
            "validate_field",
            None,
        )

        if not callable(validator):
            raise LiveRequestError(
                "This Live component does not support form validation."
            )

        return validator(
            validation["field"],
            data=validation["data"],
        )

    # ------------------------------------------------------------------
    # Method execution
    # ------------------------------------------------------------------

    def execute_method(self, name: str, args: list[Any], kwargs: dict[str, Any], data: dict[str, Any] | None = None) -> Any:
        method = self.executable.get_method(name)

        if method is None:
            raise Http404("Unknown Live method.")

        action_kwargs = {
            **(data or {}),
            **kwargs,
        }

        return method.execute(
            self.executable,
            self.request,
            *args,
            **action_kwargs,
        )

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def dispatch(self) -> JsonResponse:
        payload = self.get_payload()

        if payload.get("live") is not True:
            raise LiveRequestError("Invalid Live request.")

        self.restore_component(payload)

        self.apply_updates(
            self.get_updates(payload)
        )

        validation_request = self.get_validation(payload)
        validation_result = None

        if validation_request is not None:
            validation_result = self.validate_field(
                validation_request
            )

        method_name = self.get_method_name(payload)
        result = None

        if method_name is not None:
            args, kwargs = self.get_arguments(payload)

            result = self.execute_method(
                method_name,
                args,
                kwargs,
            )

        elif not self.get_updates(payload) and validation_request is None:
            raise LiveRequestError(
                "A Live request must contain an action, "
                "state update, or validation request."
            )

        renderer = LiveRenderer(
            self.executable,
            self.request,
        )

        html = renderer.render_content()

        state = self.executable.dehydrate()
        metadata = self.executable.dehydrate_metadata()
        dirty = sorted(self.executable.dirty_state)

        snapshot = self.create_snapshot()

        response_data = {
            "success": True,
            "result": result,
            "state": state,
            "metadata": metadata,
            "snapshot": snapshot,
            "dirty": dirty,
            "html": html,
        }

        if validation_result is not None:
            response_data["validation"] = validation_result

        self.executable.mark_clean()

        return JsonResponse(response_data)
