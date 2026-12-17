from typing import Any, Literal

from django import template
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe
from djangospice.live.registry import Registry
from djangospice.live.component import LiveComponent
from djangospice.live.exceptions import ComponentNotFound
from djangospice.live.renderer import LiveRenderer
from djangospice.live.forms.renderer import FormRenderer


register = template.Library()

ValidationTrigger = Literal["blur", "change", "input"]


def _render(content: str) -> SafeString:
    """Return renderer-generated HTML as safe template output."""
    return format_html("{}", content)


@register.simple_tag(takes_context=True)
def live_component(context: template.Context, identifier: str, **kwargs: Any) -> SafeString:
    """
    Template tag to dynamically render a registered Live component.

    Usage:
        {% load live %}

        {% live_component "users:UserList" %}
        {% live_component "users:UserList" status="active" %}
    """
    try:
        component_klass = Registry.get(identifier)
    except KeyError as exc:
        return mark_safe(str(exc))

    if not issubclass(component_klass, LiveComponent):
        return mark_safe(
            f"'{identifier}' is not a registered LiveComponent."
        )

    request = context.get("request")

    if request is None:
        raise template.TemplateSyntaxError(
            "The live_component tag requires a request in the "
            "template context."
        )

    try:
        component_kwargs = {
            **request.GET.dict(),
            **kwargs,
        }

        component = component_klass(**component_kwargs)
        component.set_request(request)

        component.initialize()
        component.configure()
        component.authorize()
        component.mount()

        renderer = LiveRenderer(
            component,
            request
        )

        response = renderer.render()

        return mark_safe(
            response.content.decode(response.charset)
        )

    except ComponentNotFound:
        return mark_safe("")


@register.simple_tag
def live_field(
    form,
    name: str,
    trigger: ValidationTrigger = "blur",
    debounce: int | None = None,
    validate: bool = True,
) -> SafeString:
    """Render a complete reactive form field."""
    return _render(
        FormRenderer.render_field(
            form,
            name,
            validate=validate,
            trigger=trigger,
            debounce=debounce,
        )
    )


@register.simple_tag
def live_fields(
    form,
    trigger: ValidationTrigger = "blur",
    debounce: int | None = None,
    validate: bool = True,
) -> SafeString:
    """Render all reactive form fields."""
    return _render(
        FormRenderer.render_fields(
            form,
            validate=validate,
            trigger=trigger,
            debounce=debounce,
        )
    )


@register.simple_tag
def live_input(
    form,
    name: str,
    trigger: ValidationTrigger = "blur",
    debounce: int | None = None,
    validate: bool = True,
) -> SafeString:
    """Render a reactive form input."""
    bound_field = FormRenderer.get_bound_field(form, name)

    return _render(
        FormRenderer.render_input(
            bound_field,
            validate=validate,
            trigger=trigger,
            debounce=debounce,
        )
    )


@register.simple_tag
def live_label(form, name: str) -> SafeString:
    """Render a form field label."""
    bound_field = FormRenderer.get_bound_field(form, name)

    return _render(
        FormRenderer.render_label(bound_field)
    )


@register.simple_tag
def live_error(form, name: str) -> SafeString:
    """Render errors for a particular field."""
    bound_field = FormRenderer.get_bound_field(form, name)

    return _render(
        FormRenderer.render_errors(bound_field)
    )


@register.simple_tag
def live_errors(form) -> SafeString:
    """Render non-field form errors."""
    return _render(
        FormRenderer.render_non_field_errors(form)
    )


@register.simple_tag
def live_help(form, name: str) -> SafeString:
    """Render field help text."""
    bound_field = FormRenderer.get_bound_field(form, name)

    return _render(
        FormRenderer.render_help(bound_field)
    )
