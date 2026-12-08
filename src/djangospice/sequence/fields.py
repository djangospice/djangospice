
from django.core.exceptions import ImproperlyConfigured
from django.db import models, router

from .settings import settings 
from .definitions import SequenceDefinition


class SequenceField(models.BigIntegerField):
    description = "Djangospice database sequence"

    def __init__(
        self,
        *,
        sequence_name=None,
        naming_template=None,
        scope=None,
        start=1,
        increment=1,
        min_value=1,
        max_value=None,
        cycle=False,
        cache=1,
        backend="auto",
        **kwargs,
    ):
        if kwargs.get("primary_key"):
            raise ImproperlyConfigured(
                "SequenceField cannot be used as a primary key."
            )

        self._explicit_sequence_name = sequence_name
        self.naming_template = naming_template

        self._sequence_options = {
            "scope": scope,
            "start": start,
            "increment": increment,
            "min_value": min_value,
            "max_value": max_value,
            "cycle": cycle,
            "cache": cache,
            "backend": backend,
        }

        self.sequence_name = None

        self.sequence_scope = scope
        self.sequence_start = start
        self.sequence_increment = increment
        self.sequence_min_value = min_value
        self.sequence_max_value = max_value
        self.sequence_cycle = cycle
        self.sequence_cache = cache
        self.sequence_backend = backend

        kwargs.setdefault("editable", False)
        super().__init__(**kwargs)

        if sequence_name is not None:
            self._configure_sequence(sequence_name)

    def _configure_sequence(self, name):
        from .naming import SequenceNaming
        name = SequenceNaming.validate_name(name)

        definition = SequenceDefinition(
            name=name,
            **self._sequence_options,
        )

        self.sequence_name = definition.name
        self.sequence_scope = definition.scope
        self.sequence_start = definition.start
        self.sequence_increment = definition.increment
        self.sequence_min_value = definition.min_value
        self.sequence_max_value = definition.max_value
        self.sequence_cycle = definition.cycle
        self.sequence_cache = definition.cache
        self.sequence_backend = definition.backend

    def contribute_to_class(self, cls, name, private_only=False):
        super().contribute_to_class(
            cls,
            name,
            private_only=private_only,
        )

        if cls._meta.abstract:
            return

        if self._explicit_sequence_name is not None:
            return

        template = (self.naming_template or settings.SEQUENCE_NAME_TEMPLATE)

        from .naming import SequenceNaming
        resolver = SequenceNaming(template=template)

        generated_name = resolver.resolve(
            model=cls,
            field_name=name,
        )

        self._configure_sequence(generated_name)

    @property
    def definition(self):
        if self.sequence_name is None:
            raise ImproperlyConfigured(
                "Sequence name has not been resolved for this field."
            )

        return SequenceDefinition(
            name=self.sequence_name,
            scope=self.sequence_scope,
            start=self.sequence_start,
            increment=self.sequence_increment,
            min_value=self.sequence_min_value,
            max_value=self.sequence_max_value,
            cycle=self.sequence_cycle,
            cache=self.sequence_cache,
            backend=self.sequence_backend,
        )

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()

        if self._explicit_sequence_name is not None:
            kwargs["sequence_name"] = self._explicit_sequence_name

        if self.naming_template is not None:
            kwargs["naming_template"] = self.naming_template

        if self.sequence_scope is not None:
            kwargs["scope"] = self.sequence_scope

        if self.sequence_start != 1:
            kwargs["start"] = self.sequence_start

        if self.sequence_increment != 1:
            kwargs["increment"] = self.sequence_increment

        if self.sequence_min_value != 1:
            kwargs["min_value"] = self.sequence_min_value

        if self.sequence_max_value is not None:
            kwargs["max_value"] = self.sequence_max_value

        if self.sequence_cycle:
            kwargs["cycle"] = True

        if self.sequence_cache != 1:
            kwargs["cache"] = self.sequence_cache

        if self.sequence_backend != "auto":
            kwargs["backend"] = self.sequence_backend

        return name, path, args, kwargs


    def pre_save(self, model_instance, add):
        value = getattr(model_instance, self.attname)

        if value is not None or not add:
            return value

        using = (
            getattr(model_instance, "_sequence_using", None)
            or model_instance._state.db
            or router.db_for_write(
                model_instance.__class__,
                instance=model_instance,
            )
            or "default"
        )

        from .utils import get_sequence_service
        value = get_sequence_service(using=using).next_value(
            self.sequence_name,
            scope=self.sequence_scope,
        )

        setattr(model_instance, self.attname, value)

        return value

  