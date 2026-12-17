from __future__ import annotations

from typing import Any

from django import forms
from django.core.exceptions import ImproperlyConfigured

from .errors import ValidationErrors


class LiveValidator:
    """
    Validate Django forms and individual fields for Live components.
    """

    def __init__(self, component) -> None:
        self.component = component
        self.errors = ValidationErrors()

    def get_form(
        self,
        form_class: type[forms.BaseForm],
        data: dict[str, Any] | None = None,
        *,
        initial: dict[str, Any] | None = None,
        prefix: str | None = None,
    ) -> forms.BaseForm:

        if not isinstance(form_class, type) or not issubclass(
            form_class,
            forms.BaseForm,
        ):
            raise ImproperlyConfigured(
                "form_class must be a Django Form or ModelForm class."
            )

        if data is None:
            data = self.component.get_form_data()

        return form_class(
            data=data,
            initial=initial,
            prefix=prefix,
        )

    def validate(
        self,
        form_class: type[forms.BaseForm],
        data: dict[str, Any] | None = None,
        *,
        initial: dict[str, Any] | None = None,
        prefix: str | None = None,
    ) -> dict[str, Any]:
        """
        Validate the entire form.
        """

        form = self.get_form(
            form_class,
            data,
            initial=initial,
            prefix=prefix,
        )

        valid = form.is_valid()

        if not valid:
            self.errors.set_from_form(form)

            return {
                "valid": False,
                "errors": self.errors.all(),
                "cleaned_data": {},
            }

        self.errors.clear()

        return {
            "valid": True,
            "errors": {},
            "cleaned_data": dict(form.cleaned_data),
        }

    def validate_field(
        self,
        form_class: type[forms.BaseForm],
        field_name: str,
        data: dict[str, Any] | None = None,
        *,
        initial: dict[str, Any] | None = None,
        prefix: str | None = None,
    ) -> dict[str, Any]:
        """
        Validate a single field.

        Other field errors do not invalidate the requested field.
        Non-field errors are returned separately.
        """

        form = self.get_form(
            form_class,
            data,
            initial=initial,
            prefix=prefix,
        )

        if field_name not in form.fields:
            raise LookupError(
                f"Field '{field_name}' does not exist in "
                f"{form_class.__name__}."
            )

        form.is_valid()

        bound_field = form[field_name]

        field_errors = [
            str(message)
            for message in form.errors.get(bound_field.html_name, [])
        ]

        non_field_errors = [
            str(message)
            for message in form.non_field_errors()
        ]

        self.errors.clear(field_name)

        for message in field_errors:
            self.errors.add(field_name, message)

        return {
            "field": field_name,
            "valid": not field_errors,
            "errors": field_errors,
            "non_field_errors": non_field_errors,
        }

    def clear(self, field: str | None = None) -> None:
        self.errors.clear(field)

    def has_errors(self, field: str | None = None) -> bool:
        return self.errors.has(field)

    def get_errors(self, field: str) -> list[str]:
        return self.errors.get(field)
