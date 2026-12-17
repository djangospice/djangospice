
from __future__ import annotations

from typing import Literal

from django.forms.boundfield import BoundField
from django.utils.html import format_html, format_html_join


ValidationTrigger = Literal["blur", "change", "input"]


class FormRenderer:
    """Render Django form fields with Djangospice Live attributes."""

    @staticmethod
    def get_bound_field(form, name: str) -> BoundField:
        try:
            return form[name]
        except KeyError as exc:
            raise ValueError(f"Unknown form field: {name}") from exc

    @staticmethod
    def get_state_name(bound_field: BoundField) -> str:
        component = getattr(
            bound_field.form,
            "live_component",
            None,
        )

        if component is not None:
            return component.field_state_map.get(
                bound_field.name,
                bound_field.name,
            )

        return bound_field.name

    @staticmethod
    def get_error_id(bound_field: BoundField) -> str:
        return f"{bound_field.auto_id}_errors"

    @staticmethod
    def get_help_id(bound_field: BoundField) -> str:
        return f"{bound_field.auto_id}_help"

    @classmethod
    def get_validation_directive(
        cls,
        trigger: ValidationTrigger = "blur",
        debounce: int | None = None,
    ) -> str:
        if trigger not in {"blur", "change", "input"}:
            raise ValueError(
                f"Unsupported validation trigger: {trigger}"
            )

        if debounce is not None:
            if debounce < 0:
                raise ValueError(
                    "Debounce must be zero or greater."
                )

            return f"live:validate.{trigger}.{debounce}ms"

        return f"live:validate.{trigger}"

    @classmethod
    def render_label(cls, bound_field: BoundField) -> str:
        return str(bound_field.label_tag())

    @classmethod
    def render_input(
        cls,
        bound_field: BoundField,
        *,
        validate: bool = True,
        trigger: ValidationTrigger = "blur",
        debounce: int | None = None,
    ) -> str:
        attrs = {
            "live:model": cls.get_state_name(bound_field),
            "aria-invalid": str(
                bool(bound_field.errors)
            ).lower(),
        }

        if validate:
            attrs[
                cls.get_validation_directive(
                    trigger=trigger,
                    debounce=debounce,
                )
            ] = ""

        described_by = []

        if bound_field.help_text:
            described_by.append(cls.get_help_id(bound_field))

        described_by.append(cls.get_error_id(bound_field))

        attrs["aria-describedby"] = " ".join(described_by)

        return str(bound_field.as_widget(attrs=attrs))

    @classmethod
    def render_errors(
        cls,
        bound_field: BoundField,
    ) -> str:
        return str(
            format_html(
                '<ul id="{}" '
                'class="live-field-errors" '
                'data-live-errors="{}" '
                'aria-live="polite">'
                '{}</ul>',
                cls.get_error_id(bound_field),
                cls.get_state_name(bound_field),
                format_html_join(
                    "",
                    "<li>{}</li>",
                    ((error,) for error in bound_field.errors),
                ),
            )
        )

    @classmethod
    def render_help(
        cls,
        bound_field: BoundField,
    ) -> str:
        if not bound_field.help_text:
            return ""

        return str(
            format_html(
                '<small id="{}" class="live-field-help">{}</small>',
                cls.get_help_id(bound_field),
                bound_field.help_text,
            )
        )

    @classmethod
    def render_field(
        cls,
        form,
        name: str,
        *,
        validate: bool = True,
        trigger: ValidationTrigger = "blur",
        debounce: int | None = None,
    ) -> str:
        bound_field = cls.get_bound_field(form, name)

        has_errors = bool(bound_field.errors)

        return str(
            format_html(
                '<div class="live-field {}" '
                'data-live-field="{}">'
                '<div class="live-field-label">{}</div>'
                '<div class="live-field-control">{}</div>'
                '{}'
                '{}'
                '</div>',
                "has-errors" if has_errors else "",
                cls.get_state_name(bound_field),
                cls.render_label(bound_field),
                cls.render_input(
                    bound_field,
                    validate=validate,
                    trigger=trigger,
                    debounce=debounce,
                ),
                cls.render_help(bound_field),
                cls.render_errors(bound_field),
            )
        )

    @classmethod
    def render_non_field_errors(cls, form) -> str:
        errors = form.non_field_errors()

        if not errors:
            return ""

        return str(
            format_html(
                '<ul class="live-form-errors" '
                'data-live-errors="__all__" '
                'aria-live="polite">'
                '{}</ul>',
                format_html_join(
                    "",
                    "<li>{}</li>",
                    ((error,) for error in errors),
                ),
            )
        )

    @classmethod
    def render_fields(
        cls,
        form,
        *,
        validate: bool = True,
        trigger: ValidationTrigger = "blur",
        debounce: int | None = None,
    ) -> str:
        return str(
            format_html_join(
                "",
                "{}",
                (
                    (
                        cls.render_field(
                            form,
                            bound_field.name,
                            validate=validate,
                            trigger=trigger,
                            debounce=debounce,
                        ),
                    )
                    for bound_field in form
                ),
            )
        )
