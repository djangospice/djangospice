
from djangospice.html.component import Component
from djangospice.utils import get_template_name
from .widget import Widget
from .apps import namespace


class WidgetPlaceholder(Component):
    template_name = get_template_name("placeholder.html", namespace)

    def __init__(self, widget: Widget, skeleton=None):
        self.widget = widget

        super().__init__(
            *([skeleton] if skeleton is not None else []),
            request=widget.request,
        )

    def get_context_data(self):
        return {
            **super().get_context_data(),
            "target_id": self.widget.id,
            "target_url": self.widget.url,
            "target_title": self.widget.title,
        }