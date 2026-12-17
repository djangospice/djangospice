from djangospice.html.skeleton import Skeleton
from djangospice.utils import get_template_name
from .apps import namespace


class TableSkeleton(Skeleton):
    template_name = get_template_name("skeleton.html", namespace)

    def __init__(self, rows=5, columns=5, **kwargs):
        self.rows = rows
        self.columns = columns

        super().__init__(**kwargs)

    def get_context_data(self):
        return {
            **super().get_context_data(),
            "rows": range(self.rows),
            "columns": range(self.columns),
        }