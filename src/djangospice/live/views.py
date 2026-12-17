from typing import Any

from django.http import HttpRequest, HttpResponse, JsonResponse

from djangospice.exec.identity import ClassIdentity
from djangospice.exec.views import ExecutableView

from .component import LiveComponent
from .dispatchers import LiveDispatcher
from .exceptions import LiveRequestError
from .resolver import Resolver


class LiveView(ExecutableView):
    """
    Dedicated HTTP endpoint for Djangospice Live components.

    Reuses ExecutableView for executable resolution, instance creation,
    request preparation, initialization, and authorization.

    Live interactions are handled by LiveDispatcher.
    """

    dispatchers = (
        LiveDispatcher,
    )

    def get_executable(self, app_name: str, class_name: str) -> type[LiveComponent]:
        identifier = ClassIdentity.build(
            app_name,
            class_name,
        ).to_string()

        return Resolver.resolve(identifier)

    def initialize_instance(self, instance: LiveComponent) -> None:
        instance.initialize()
        instance.configure()
        instance.authorize()
        instance.mount()
        instance.boot()

    def prepare_instance(self, instance: Any, request: HttpRequest, action: str | None = None, **kwargs: Any) -> None:
        """
        Restore Live state before the executable lifecycle runs.
        """

        super().prepare_instance(instance, request, action=action, **kwargs)

        if not isinstance(instance, LiveComponent):
            return

        if request.method.upper() != "POST":
            return

        if request.content_type != "application/json":
            raise LiveRequestError("Live interactions require a JSON request.")

        dispatcher = LiveDispatcher(
            executable=instance,
            request=request,
            action=action,
        )

        payload = dispatcher.get_payload()

        if payload.get("live") is not True:
            raise LiveRequestError("Invalid Live request.")

        dispatcher.restore_component(payload)

    def handle_error(self, error: Exception, *, status: int = 400) -> JsonResponse:
        """Return a consistent Live JSON error response."""

        return JsonResponse(
            {
                "success": False,
                "error": str(error),
            },
            status=status,
        )

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any ) -> HttpResponse:
        """
        Delegate executable resolution and dispatch.

        Convert invalid Live request payloads into JSON responses.
        """

        try:
            return super().dispatch(request, *args, **kwargs )

        except LiveRequestError as exc:
            if request.method.upper() == "POST":
                return self.handle_error(exc)
            raise
