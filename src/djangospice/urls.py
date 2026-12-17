from django.urls import include, path

from djangospice.api.discovery import discover_routers
from djangospice.api.router import APIRouter
from djangospice.package.routing import Routing
from djangospice.socket.consumers import DefaultConsumer


def api_urlpatterns():
    router = APIRouter()
    router.include(discover_routers())

    return [
        path("api/", include(router.urls))
    ]


def http_urlpatterns():
    urls = Routing.build_urlpatterns()
    return [
        path("", include(urls))
    ]


def websocket_urlpatterns():
    return [
        path(
            "ws/realtime/",
            DefaultConsumer.as_asgi(),
            name="djangospice-realtime",
        ),
        *Routing.collect_urlpatterns(
            module_type="websocket",
            attribute="websocket_urlpatterns",
        ),
    ]

