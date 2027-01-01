
from __future__ import annotations

from typing import Any
from uuid import uuid4

from django.http import HttpRequest, HttpResponse
from django.template.loader import render_to_string
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe

from .component import LiveComponent
from .exceptions import ComponentNotFound
from .snapshot import SnapshotManager


class LiveRenderer:
    """
    Render a Live component.

    Supports:
    - Initial rendering with the Live root wrapper.
    - Subsequent rendering of the component's inner HTML.

    Both rendering paths share the same lifecycle.
    """

    def __init__(
        self,
        component: LiveComponent,
        request: HttpRequest,
        *,
        template_name: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        self.component = component
        self.request = request
        self.template_name = template_name
        self.extra_context = context or {}

        self.component_id = uuid4().hex

    # ------------------------------------------------------------------
    # Template
    # ------------------------------------------------------------------

    def get_template_name(self) -> str:
        """Resolve the component template."""

        template_name = (
            self.template_name
            or getattr(self.component, "template_name", None)
        )

        if not template_name:
            from django.core.exceptions import ImproperlyConfigured

            raise ImproperlyConfigured(
                f"{type(self.component).__name__} must define "
                "a template_name or receive one during rendering."
            )

        return template_name

    # ------------------------------------------------------------------
    # Context
    # ------------------------------------------------------------------

    def get_context_data(self) -> dict[str, Any]:
        """Build the component rendering context."""

        context = self.component.get_context_data()

        context.update(self.extra_context)

        context.update({
            "live_component": self.component,
            "live_id": self.component_id,
            "live_url": self.component.dispatch_url(),
        })

        return context

    # ------------------------------------------------------------------
    # Template rendering
    # ------------------------------------------------------------------

    def render_template(self, context: dict[str, Any]) -> str:
        """Render the component template."""

        return render_to_string(
            self.get_template_name(),
            context,
            request=self.request,
        )

    def _render(self) -> tuple[str, dict[str, Any]]:
        """
        Execute the component rendering lifecycle.

        before_render() and after_render() are managed here,
        ensuring both rendering paths behave identically.
        """

        self.component.before_render()

        try:
            context = self.get_context_data()
            content = self.render_template(context)

        finally:
            self.component.after_render()

        return content, context

    def render_content(self) -> str:
        """Render only the component's inner HTML."""

        content, _ = self._render()

        return content

    # ------------------------------------------------------------------
    # Root wrapper
    # ------------------------------------------------------------------

    def wrap(self, content: str, context: dict[str, Any], snapshot: str ) -> SafeString:
        """Wrap the rendered template in the Live root element."""

        return format_html(
            (
                '<div data-live '
                'data-live-id="{}" '
                'data-live-component="{}" '
                'data-live-url="{}" '
                'data-live-snapshot="{}">'
                '{}'
                '</div>'
            ),
            context["live_id"],
            str(self.component.identity),
            context["live_url"],
            snapshot,
            mark_safe(content),
        )

    # ------------------------------------------------------------------
    # Initial rendering
    # ------------------------------------------------------------------

    def render(self) -> HttpResponse:
        """Render the complete Live component."""
    
        content, context = self._render()

        # Create the snapshot only after the rendering lifecycle.
        snapshot = SnapshotManager.create(
            self.component,
            self.request,
        )

        html = self.wrap(
            content,
            context,
            snapshot,
        )

        return HttpResponse(html)


def render(component: LiveComponent, request: HttpRequest) -> SafeString:
    """Render a Live component for use in a template tag."""

    try:
        response = LiveRenderer(
            component,
            request,
        ).render()

        return mark_safe(
            response.content.decode(response.charset)
        )

    except ComponentNotFound:
        return mark_safe("")
