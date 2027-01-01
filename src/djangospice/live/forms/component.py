
from __future__ import annotations

from typing import Any, ClassVar, Mapping

from django import forms
from django.core.exceptions import ImproperlyConfigured
from djangospice.exec.decorators import post
from djangospice.live.component import LiveComponent
from djangospice.live.props import LiveBoolean

from .validator import LiveValidator


class FormComponent(LiveComponent):
    """
    Base component for reactive Django forms.

    Django Form and ModelForm classes remain responsible for field
    definitions, validation, cleaning and model integration.

    Form fields map to Live state properties by name unless an
    explicit field_state_map is provided.
    """

    form_class: ClassVar[type[forms.BaseForm] | None] = None

    field_state_map: ClassVar[dict[str, str]] = {}

    submitted = LiveBoolean(False)

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.validator = LiveValidator(self)

    @property
    def errors(self):
        return self.validator.errors

    def get_form_class(self) -> type[forms.BaseForm]:
        form_class = self.form_class

        if form_class is None:
            raise ImproperlyConfigured(
                f"{type(self).__name__} must define a form_class."
            )

        if not isinstance(form_class, type) or not issubclass(
            form_class,
            forms.BaseForm,
        ):
            raise ImproperlyConfigured(
                "form_class must be a Django Form or ModelForm class."
            )

        return form_class

    def get_form_data(self) -> dict[str, Any]:
        form_class = self.get_form_class()
        data: dict[str, Any] = {}

        for field_name in form_class.base_fields:
            state_name = self.field_state_map.get(
                field_name,
                field_name,
            )

            if self.has_state(state_name):
                data[field_name] = self.get_state_value(state_name)

        return data

    def get_form_initial(self) -> dict[str, Any]:
        return {}

    def get_form_prefix(self) -> str | None:
        return None

    def get_form(self, *, bound: bool | None = None) -> forms.BaseForm:
        if bound is None:
            bound = self.submitted

        data = self.get_form_data() if bound else None

        form = self.get_form_class()(
            data=data,
            initial=self.get_form_initial(),
            prefix=self.get_form_prefix(),
        )

        form.live_component = self

        return form
        
    def clear_errors(self, field: str | None = None) -> None:
        self.errors.clear(field)

    def validate_form(self) -> bool:
        self.submitted = True

        result = self.validator.validate(
            self.get_form_class(),
            data=self.get_form_data(),
            initial=self.get_form_initial(),
            prefix=self.get_form_prefix(),
        )

        return result["valid"]

    def validate_field(
        self,
        field_name: str,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Validate one field against submitted browser data.

        Submitted data uses Django form field names, while component
        state may use different names through field_state_map.
        """
        if field_name not in self.get_form_class().base_fields:
            raise LookupError(
                f"Unknown form field: {field_name}"
            )

        result = self.validator.validate_field(
            self.get_form_class(),
            field_name,
            data=data if data is not None else self.get_form_data(),
            initial=self.get_form_initial(),
            prefix=self.get_form_prefix(),
        )

        return result

    def get_cleaned_data(self) -> dict[str, Any]:
        result = self.validator.validate(
            self.get_form_class(),
            data=self.get_form_data(),
            initial=self.get_form_initial(),
            prefix=self.get_form_prefix(),
        )

        if not result["valid"]:
            return {}

        return result["cleaned_data"]

    def reset_form(self) -> None:
        self.validator.clear()
        self.submitted = False

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)

        context["form"] = self.get_form()
        context["form_errors"] = self.errors

        return context

    @post
    def reset_form_action(self) -> None:
        self.reset_state()
        self.reset_form()


    def dehydrate_metadata(self) -> dict[str, Any]:
        metadata = super().dehydrate_metadata()

        metadata["form"] = {
            "errors": self.errors.all(),
        }

        return metadata

    def hydrate_metadata(self, data: Mapping[str, Any]) -> None:
        super().hydrate_metadata(data)

        form_metadata = data.get("form", {})

        if not isinstance(form_metadata, Mapping):
            return

        errors = form_metadata.get("errors", {})

        if isinstance(errors, Mapping):
            self.errors.set(errors)
