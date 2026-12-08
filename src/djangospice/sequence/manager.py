
from django.db import models, router


class SequenceManager(models.Manager):
    """
    Default manager for SequenceModel subclasses.

    Provides automatic SequenceField allocation during bulk_create()
    without requiring a custom QuerySet.
    """

    def allocate_sequences(self, objs, *, using=None):
        """
        Allocate missing values for every SequenceField declared
        on the concrete model.
        """
        if not objs:
            return objs

        using = (
            using
            or self._db
            or router.db_for_write(self.model)
            or "default"
        )

        from .fields import SequenceField

        fields = [
            field
            for field in self.model._meta.concrete_fields
            if isinstance(field, SequenceField)
        ]

        if not fields:
            return objs

        from .utils import get_sequence_service
        service = get_sequence_service(using=using)

        for field in fields:
            pending = [
                obj
                for obj in objs
                if getattr(obj, field.attname) is None
            ]

            if not pending:
                continue

            values = service.next_values(
                field.sequence_name,
                len(pending),
                scope=field.sequence_scope,
            )

            if len(values) != len(pending):
                raise RuntimeError(
                    f"Sequence '{field.sequence_name}' returned "
                    f"{len(values)} values, expected {len(pending)}."
                )

            for obj, value in zip(pending, values):
                setattr(obj, field.attname, value)

        return objs

    def bulk_create(self, objs, **kwargs):
        """
        Allocate sequence values before bulk insertion.

        Respects the manager's database alias and an explicitly
        supplied using argument.
        """
        objs = list(objs)

        if not objs:
            return super().bulk_create(objs, **kwargs)

        using = kwargs.get("using") or self._db

        if using is None:
            using = router.db_for_write(
                self.model,
                **kwargs,
            ) or "default"

        self.allocate_sequences(
            objs,
            using=using,
        )

        return super().bulk_create(objs, **kwargs)
