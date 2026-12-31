
from djangospice.exec.actions import Action

from djangospice.core.serializable import Serializable


class DatabaseMessage(Serializable):

    def __init__(
        self,
        *,
        title: str = "",
        body: str = "",
        icon: str | None = None,
        image: str | None = None,
        url: str = "",
        actions: list[Action] | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)

        self.title = title
        self.body = body
        self.icon = icon
        self.image = image
        self.url = url
        self.actions = list(actions or [])

    def with_action(self,  action: Action):
        self.actions.append(action)
        return self

    def with_actions(self, *actions):
        self.actions.extend(actions)
        return self

    def get_actions(self):
        return self.actions

    def with_title(self, value: str):
        self.title = value
        return self

    def with_body(self, value: str):
        self.body = value
        return self

    def with_icon(self, value: str):
        self.icon = value
        return self

    def with_image(self, value: str):
        self.image = value
        return self

    def with_url(self, value: str):
        self.url = value
        return self
