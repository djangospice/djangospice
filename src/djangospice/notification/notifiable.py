from typing import Any


class Notifiable:

    def notify(self, notification: Any):
        from .notifier import Notifier
        Notifier.send(self, notification)


        