from typing import Any

from djangospice.exec.executable import Executable
from djangospice.utils import safe_reverse

from .apps import namespace


class Actionable(Executable):

    def __init__(self, **kwargs: Any) -> None:
        action = kwargs.pop("action", None)
        model = kwargs.pop("model", None)
       
        super().__init__(**kwargs)
        
        from .models import Notification
        self.notification: Notification | None = model
        self.action = action

    @property
    def action_id(self):
        return f"{self.action}_{self.notification.pk}"

    def action_completed(self):
        try:
            action = self.notification.actions.filter(key=self.action_id).first()
            if action is not None:
                action.mark_as_completed(self.user)
        except Exception:
            pass

                   
    def dispatch_url(self):
        return safe_reverse(
            view_name="notification_view",
            app_name=namespace,
            kwargs={
                "app_name": self.identity.app_name,
                "class_name": self.identity.class_name,
            },
        )

