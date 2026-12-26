from djangospice.core.serializable import Serializable


class Operation(Serializable):
    name = None
    label = None
    description = None

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

        if cls.name is None:
            raise TypeError(
                f"{cls.__name__} must define a name."
            )