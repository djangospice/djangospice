
from collections import defaultdict

from django.core.checks import Error

from .fields import SequenceField


def validate_sequence_names(models):
    """
    Validate sequence names across concrete Django models.

    Rules:
        1. Automatically generated names must be unique.
        2. Explicitly named sequences may be shared.
        3. Shared sequences must have identical definitions.
        4. Abstract, proxy and swapped models are excluded.

    Returns:
        A list of Django system check errors.
    """
    definitions = defaultdict(list)
    errors = []

    for model in models:
        if (
            model._meta.abstract
            or model._meta.proxy
            or model._meta.swapped
        ):
            continue

        for field in model._meta.concrete_fields:
            if not isinstance(field, SequenceField):
                continue

            definition = field.definition

            definitions[definition.key].append({
                "model": model,
                "field": field,
                "definition": definition,
                "explicit": field._explicit_sequence_name is not None,
            })

    for key, entries in definitions.items():
        if len(entries) <= 1:
            continue

        declarations = [
            f"{entry['model']._meta.label}.{entry['field'].name}"
            for entry in entries
        ]

        all_explicit = all(
            entry["explicit"]
            for entry in entries
        )

        identical_definitions = all(
            entry["definition"] == entries[0]["definition"]
            for entry in entries[1:]
        )

        # Explicit sharing is permitted only when all definitions
        # are identical.
        if all_explicit and identical_definitions:
            continue

        if not all_explicit:
            message = (
                f"Sequence name collision for '{key}'. "
                f"Fields: {', '.join(declarations)}. "
                "Automatically generated sequence names must be unique. "
                "Use distinct naming templates or explicitly configure "
                "a shared sequence."
            )

        else:
            message = (
                f"Conflicting definitions for shared sequence '{key}'. "
                f"Fields: {', '.join(declarations)}. "
                "All fields sharing an explicitly named sequence must "
                "have identical definitions."
            )

        errors.append(
            Error(
                message,
                obj=entries[0]["field"],
                id="djangospice_sequences.E001",
            )
        )

    return errors
