from abc import ABC
from slugify import slugify

from djangospice.core.serializable import Serializable


class Event(Serializable, ABC):

    name = "base_event"

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

        if "name" not in cls.__dict__:
            cls.name = slugify(cls.__name__, separator="_")

    def __str__(self) -> str:
        return self.name


