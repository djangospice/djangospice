from __future__ import annotations

from typing import Any, ClassVar

from django.db.models import Model, QuerySet

from djangospice.exec.executable import Executable
from djangospice.html.component import Component
from djangospice.http.headers import HTMXHeaders
from djangospice.http.response import Response
from djangospice.utils import safe_reverse

from .apps import namespace


class Widget(Executable, Component):
    """
    Base class for Djangospice UI widgets.

    Widget combines executable behavior with component rendering.

    Responsibilities:
    - action registration and binding
    - request visibility and data resolution
    - model/queryset access
    - HTMX refresh configuration
    - caching
    - HTTP response generation

    Component owns composition, slots, context and rendering.
    Executable owns identity, URL generation and method dispatch.
    """

    # ------------------------------------------------------------------
    # Class configuration
    # ------------------------------------------------------------------

    description: ClassVar[str] = ""
    suffix: ClassVar[str] = "Widget"

    priority: ClassVar[int] = 100

    model: ClassVar[type[Model] | None] = None
    object_parameter: ClassVar[str] = "id"
    objects_parameter: ClassVar[str] = "ids"

    namespace: ClassVar[str] = namespace

    lazy: ClassVar[bool] = True

    refreshable: ClassVar[bool] = False
    refresh_interval: ClassVar[int | None] = None

    cache_timeout: ClassVar[int | None] = None


    # ------------------------------------------------------------------
    # Initialization
    # ------------------------------------------------------------------

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    @property
    def is_lazy_fetch(self) -> bool:
        request = self.request

        if request is None:
            return False

        if request.headers.get("HX-Request") != "true":
            return False

        match = request.resolver_match

        return bool(
            match
            and match.view_name == self.namespace
            and match.kwargs.get("app_name") == self.app_name
            and match.kwargs.get("class_name") == self.class_name
        )

    def get_skeleton(self):
        return None

    def has_skeleton(self):
        return bool(self.get_skeleton())

    def get_refresh_event(self) -> str:
        return f"refresh_{self.id}"

    def get_widget_target(self) -> str:
        return f"#{self.id}"

    def get_refresh_swap(self) -> str:
        return "outerHTML"

    def get_refresh_command(self) -> str:
        return f"{self.get_refresh_event()} from:body"

    def configure(self) -> None:
        (
            self.attributes.get(self.url)
            .target(self.get_widget_target())
            .trigger(self.get_refresh_command())
            .swap(self.get_refresh_swap())
        )

    def get_data(self):
        if self.request is None:
            return None

        data = self.request.GET.copy()

        if self.request.method in {"POST", "PUT", "PATCH"}:
            data.update(self.request.POST)

        return data
    
    def get_value(self, name: str) -> Any:
        data = self.get_data()
        return data.get(name) if data is not None else None

    def get_list(self, name: str) -> list[Any]:
        data = self.get_data()
        return data.getlist(name) if data is not None else []

    def get_queryset(self) -> QuerySet[Model]:
        if self.model is None:
            raise NotImplementedError(
                f"{self.__class__.__name__} must define "
                "'model' or override 'get_queryset()'."
            )

        return self.model._default_manager.all()

    def get_object(self) -> Model | None:
        pk = self.get_value(self.object_parameter)

        if not pk:
            return None

        return self.get_queryset().filter(pk=pk).first()

    def get_objects(self) -> tuple[Model, ...]:
        ids = self.get_list(self.objects_parameter)

        if not ids:
            obj = self.get_object()
            return (obj,) if obj else ()

        return tuple(
            self.get_queryset().filter(pk__in=ids)
        )

    def should_cache(self) -> bool:
        return self.cache_timeout is not None

    def cache_key(self) -> str:
        return ":".join(
            (
                self.namespace,
                self.identifier,
                self.cache_identifier(),
                self.generate_state_hash(),
            )
        )

    def cache_identifier(self) -> str:
        user = self.user

        if user and user.is_authenticated:
            return str(user.pk)

        return "anonymous"

    def generate_state_hash(self) -> str:
        return "default"

    def get_context_data(self) -> dict[str, Any]:
        """
        Extend the generic Component context with the widget reference.
        """
        context = super().get_context_data()
        context["widget"] = self
        context["app_view"] = self.app_view
        return context

    def response(self,  content: str | bytes = b"",
        *,
        status: int = 200,
        content_type: str = "text/html; charset=utf-8",
        template: str | None = None,
        context: dict[str, Any] | None = None,
        htmx_headers: HTMXHeaders | None = None,) -> Response:
        return Response(
            content, 
            status=status, 
            content_type=content_type, 
            template=template, 
            context=context, 
            htmx_headers=htmx_headers
        )  

    def refresh(self) -> Response:
        return Response.from_content(
            self.render_to_string()
        )
    
    def redirect_to(self, url):
        return Response.redirect_to(url)

    def navigate_to(self, url, target=None, swap="innerHTML", select=None):
        target = self.app_view if target is None else target
        select = self.app_view if select is None else select

        return Response.navigate_to(
            url,
            target=target,
            swap=swap,
            select=select,
        )

    def get(self) -> Response:
        return Response.from_content(
            self.render_to_string()
        )

    def post(self) -> Response:
        return self.method_not_allowed()

    def put(self) -> Response:
        return self.method_not_allowed()

    def patch(self) -> Response:
        return self.method_not_allowed()

    def delete(self) -> Response:
        return self.method_not_allowed()

    def method_not_allowed(self) -> Response:
        return Response.create(status=405)

    def dispatch_url(self):
        return safe_reverse(
            view_name="widget_view",
            app_name=self.namespace,
            kwargs={
                "app_name": self.identity.app_name,
                "class_name": self.identity.class_name,
            },
        )

