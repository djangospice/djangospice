
from __future__ import annotations

from typing import Any

from django import forms


class LiveForm:
    """
    Base class for forms used by Djangospice Live components.

    Uses Django Forms for field definitions, validation, and cleaned data.
    """

    form_class: type[forms.Form] | None = None

    def __init__(
        self,
        data: dict[str, Any] | None = None,
        *,
        instance=None,
        initial: dict[str, Any] | None = None,
        prefix: str | None = None,
    ) -> None:
        self.instance = instance

        self.form = self.get_form_class()(
            data=data,
            initial=initial,
            prefix=prefix,
        )

    def get_form_class(self) -> type[forms.Form]:
        if self.form_class is None:
            raise NotImplementedError(
                "A LiveForm subclass must define form_class."
            )

        if not issubclass(self.form_class, forms.BaseForm):
            raise TypeError(
                "form_class must be a Django Form or ModelForm."
            )

        return self.form_class

    @property
    def fields(self):
        return self.form.fields

    @property
    def errors(self):
        return self.form.errors

    @property
    def cleaned_data(self):
        return self.form.cleaned_data

    @property
    def is_valid(self) -> bool:
        return self.form.is_valid()

    def validate(self) -> bool:
        return self.form.is_valid()

    def get_data(self) -> dict[str, Any]:
        if not self.form.is_valid():
            return {}

        return dict(self.form.cleaned_data)

    def save(self, commit: bool = True):
        if not isinstance(self.form, forms.ModelForm):
            raise TypeError(
                "save() is only available for Django ModelForms."
            )

        if not self.form.is_valid():
            raise ValueError(
                "Cannot save an invalid form."
            )

        return self.form.save(commit=commit)

    def as_p(self) -> str:
        return self.form.as_p()

    def as_div(self) -> str:
        return self.form.as_div()
