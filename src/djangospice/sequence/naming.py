
from string import Formatter

from django.core.exceptions import ImproperlyConfigured
from .settings import settings

class SequenceNaming:
    """
    Resolves sequence names from concrete Django model metadata.
    """

    MAX_NAME_LENGTH = 150

    VARIABLES = frozenset({
        "app_label",
        "app_label_lower",
        "model_name",
        "model_name_upper",
        "field_name",
        "field_name_upper",
        "class_name",
        "class_name_lower",
    })

    def __init__(self, template=None):
        self.template = (
            settings.SEQUENCE_NAME_TEMPLATE
            if template is None
            else template
        )

        self.validate_template(self.template)

    # ---------------------------------------------------------
    # Template validation
    # ---------------------------------------------------------

    @classmethod
    def validate_template(cls, template):
        """
        Validate a sequence naming template.

        Only supported variable names are allowed.
        Format specifications, conversions, attribute access,
        indexing and nested expressions are rejected.
        """
        if not isinstance(template, str) or not template.strip():
            raise ImproperlyConfigured(
                "Sequence naming template must be a non-empty string."
            )

        try:
            for _, field_name, format_spec, conversion in (
                Formatter().parse(template)
            ):
                if field_name is None:
                    continue

                if field_name not in cls.VARIABLES:
                    raise ImproperlyConfigured(
                        f"Unknown or unsupported sequence naming "
                        f"variable: '{field_name}'."
                    )

                if format_spec or conversion:
                    raise ImproperlyConfigured(
                        "Sequence naming templates do not support "
                        "format specifications or conversions."
                    )

        except ValueError as exc:
            raise ImproperlyConfigured(
                f"Invalid sequence naming template: {exc}"
            ) from exc

        return template

    # ---------------------------------------------------------
    # Name resolution
    # ---------------------------------------------------------

    def resolve(self, model, field_name, template=None):
        """
        Resolve a sequence name using concrete model metadata.

        A field-specific template overrides the resolver's
        configured default template.
        """
        if model is None or not hasattr(model, "_meta"):
            raise ImproperlyConfigured(
                "Sequence naming requires a Django model class."
            )

        if model._meta.abstract:
            raise ImproperlyConfigured(
                "Sequence names cannot be resolved for abstract models."
            )

        if not isinstance(field_name, str) or not field_name.strip():
            raise ImproperlyConfigured(
                "Sequence field name must be a non-empty string."
            )

        field_name = field_name.strip()

        selected_template = (
            self.template if template is None else template
        )

        self.validate_template(selected_template)

        app_label = model._meta.app_label
        model_name = model._meta.model_name
        class_name = model.__name__

        values = {
            "app_label": app_label,
            "app_label_lower": app_label.lower(),
            "model_name": model_name,
            "model_name_upper": model_name.upper(),
            "field_name": field_name,
            "field_name_upper": field_name.upper(),
            "class_name": class_name,
            "class_name_lower": class_name.lower(),
        }

        try:
            name = selected_template.format(**values).strip()

        except (KeyError, ValueError, IndexError) as exc:
            raise ImproperlyConfigured(
                f"Could not resolve sequence name for "
                f"'{model._meta.label}.{field_name}': {exc}"
            ) from exc

        return self.validate_name(
            name,
            model=model,
            field_name=field_name,
        )

    # ---------------------------------------------------------
    # Resolved name validation
    # ---------------------------------------------------------

    @classmethod
    def validate_name(cls, name, *, model=None, field_name=None):
        """
        Validate a resolved sequence name.
        """
        if not isinstance(name, str):
            raise ImproperlyConfigured(
                "Sequence name must be a string."
            )

        name = name.strip()

        context = (
            f" for '{model._meta.label}.{field_name}'"
            if model is not None and field_name is not None
            else ""
        )

        if not name:
            raise ImproperlyConfigured(
                f"Sequence naming template produced an empty name{context}."
            )

        if len(name) > cls.MAX_NAME_LENGTH:
            raise ImproperlyConfigured(
                f"Generated sequence name '{name}' exceeds the "
                f"maximum length of {cls.MAX_NAME_LENGTH} characters."
            )

        if ":" in name:
            raise ImproperlyConfigured(
                f"Generated sequence name '{name}' cannot contain ':'."
            )

        return name
