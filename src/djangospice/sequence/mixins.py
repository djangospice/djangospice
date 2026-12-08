from django.core.exceptions import FieldDoesNotExist
from django.db import models,  router
from .manager import SequenceManager
from .fields import SequenceField


class SequenceMixin(models.Model):

    seq_number = SequenceField(
        blank=True,
        null=True,
        db_index=True,
        editable=False,
    )
    
    objects = SequenceManager()
    
    class Meta:
        abstract = True


    """
    Abstract Django model providing fluent sequence_field utilities.

    Models inheriting from SequenceModel can declare one or more
    SequenceField fields.
    """

    # ---------------------------------------------------------
    # Sequence service
    # ---------------------------------------------------------

    @classmethod
    def sequence_fields(cls):
        """
        Return all concrete SequenceField fields on this model.
        """
        return [
            field
            for field in cls._meta.concrete_fields
            if isinstance(field, SequenceField)
        ]

    @classmethod
    def sequence_field(cls, name):
        """
        Retrieve a SequenceField by its model field name.
        """
        try:
            field = cls._meta.get_field(name)
        except FieldDoesNotExist:
            raise FieldDoesNotExist(
                f"{cls.__name__} has no field named '{name}'."
            ) from None

        if not isinstance(field, SequenceField):
            raise TypeError(
                f"'{name}' is not a SequenceField."
            )

        return field

    # ---------------------------------------------------------
    # Sequence service
    # ---------------------------------------------------------

    @classmethod
    def sequence_service(cls, using=None):
        """
        Return a SequenceService for the selected database.
        """
        using = using or router.db_for_write(cls) or "default"
        from .utils import get_sequence_service
        return get_sequence_service(using=using)

    # ---------------------------------------------------------
    # Allocation
    # ---------------------------------------------------------

    @classmethod
    def next_sequence(cls, name, *, scope=None, using=None):
        """
        Allocate the next value from a model sequence_field.
        """
        field = cls.sequence_field(name)

        if scope is None:
            scope = field.sequence_scope

        return cls.sequence_service(using).next_value(
            field.sequence_name,
            scope=scope,
        )

    @classmethod
    def current_sequence(cls, name, *, scope=None, using=None):
        """
        Retrieve the current value of a model sequence_field.
        """
        field = cls.sequence_field(name)

        if scope is None:
            scope = field.sequence_scope

        return cls.sequence_service(using).current_value(
            field.sequence_name,
            scope=scope,
        )

    # ---------------------------------------------------------
    # Instance allocation
    # ---------------------------------------------------------

    def allocate(self, name, *, using=None):
        """
        Allocate a value and assign it to this model instance.

        Existing values are preserved.
        """
        field = self.__class__.sequence_field(name)

        current = getattr(self, field.attname)

        if current is not None:
            return current

        value = self.__class__.sequence_service(
            using
        ).next_value(
            field.sequence_name,
            scope=field.sequence_scope,
        )

        setattr(self, field.attname, value)

        return value

    # ---------------------------------------------------------
    # Saving
    # ---------------------------------------------------------

    def save(self, *args, **kwargs):
        """
        Save the model while making the selected database alias
        available to SequenceField.pre_save().
        """
        using = kwargs.get("using")

        self._sequence_using = using

        try:
            return super().save(*args, **kwargs)
        finally:
            self.__dict__.pop("_sequence_using", None)

  