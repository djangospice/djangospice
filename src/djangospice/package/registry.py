
class Middleware:

    @classmethod
    def configure(cls, middleware):
        from django.conf import settings
        
        if isinstance(middleware, str):
            middleware = [middleware]

        if not isinstance(middleware, (list, tuple)):
            raise TypeError(
                "Middleware must be a string, list or tuple."
            )

        existing = list(settings.MIDDLEWARE)

        for item in middleware:

            if not isinstance(item, str):
                raise TypeError(
                    "Middleware entries must be dotted import paths."
                )

            if item not in existing:
                existing.append(item)

        settings.MIDDLEWARE = tuple(existing)