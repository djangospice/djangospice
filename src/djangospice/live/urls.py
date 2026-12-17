
from django.urls import path

from .views import LiveView
from .apps import namespace


app_name = namespace

urlpatterns = [
    path(
        "<slug:app_name>/<slug:class_name>/",
        LiveView.as_view(),
        name="live_view",
    ),
    path(
        "<slug:app_name>/<slug:class_name>/<slug:action>/",
        LiveView.as_view(),
        name="live_action",
    ),
]
