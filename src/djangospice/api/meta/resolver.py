
from django.core.exceptions import FieldDoesNotExist


class ModelResolver:
    """Resolve Django model fields and relationship paths."""

    @staticmethod
    def resolve_field(model, path: str):
        """
        Resolve a Django field path.

        Returns:
            (resolved_model, final_field)

        For example:
            department__name

        Returns the Department model and its name field.
        """
        current_model = model
        last_field = None
        parts = path.split("__")

        try:
            for index, part in enumerate(parts):
                last_field = current_model._meta.get_field(part)

                related_model = getattr(
                    last_field,
                    "related_model",
                    None,
                )

                if index < len(parts) - 1:
                    if related_model is None:
                        return None, None

                    current_model = related_model

                elif related_model is not None:
                    current_model = related_model

            return current_model, last_field

        except (FieldDoesNotExist, AttributeError):
            return None, None

    @staticmethod
    def get_depends_on(path: str):
        parts = path.split("__")
        return parts[0] if len(parts) > 1 else None

    @staticmethod
    def get_depends_chain(path: str):
        parts = path.split("__")
        return parts[:-1] if len(parts) > 1 else []
