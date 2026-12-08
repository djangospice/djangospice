from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def get_asgi_application():
    application = getattr(settings, "ASGI_APPLICATION", None)

    if not application:
        raise ImproperlyConfigured(
            "ASGI_APPLICATION is not configured in Django settings."
        )

    if ":" in application:
        return application

    if "." not in application:
        raise ImproperlyConfigured(
            f"Invalid ASGI_APPLICATION: {application}"
        )

    module, attribute = application.rsplit(".", 1)

    return f"{module}:{attribute}"