from django.apps import apps
from django.db import router
from django.db.models.signals import post_migrate


def initialize_model_sequences(sender, using, **kwargs):

    from .fields import SequenceField
    from .service import SequenceService
    from .validation import validate_sequence_names

    errors = validate_sequence_names(apps.get_models())

    if errors:
        raise RuntimeError(
            "Sequence configuration validation failed: "
            + "; ".join(str(error.msg) for error in errors)
        )

    service = SequenceService(using=using)

    initialized = set()

    for model in sender.get_models():

        if model._meta.proxy or model._meta.swapped:
            continue

        if not router.allow_migrate_model(using, model):
            continue

        for field in model._meta.concrete_fields:

            if not isinstance(field, SequenceField):
                continue

            definition = field.definition

            if definition.key in initialized:
                continue

            service.create(definition)

            initialized.add(definition.key)


def register_sequence_signals():

    post_migrate.connect(
        initialize_model_sequences,
        dispatch_uid="djangospice_sequences_initialize",
        weak=False,
    )