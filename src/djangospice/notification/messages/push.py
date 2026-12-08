from djangospice.core.serializable import Serializable


class PushMessage(Serializable):

    def __init__(
        self,
        *,
        title: str = "",
        body: str = "",
        image: str | None = None,
        icon: str | None = None,
        sound: str | None = None,
        badge: int | None = None,
        click_action: str | None = None
    ):

        self.title = title
        self.body = body
        self.image = image
        self.icon = icon
        self.sound = sound
        self.badge = badge
        self.click_action = click_action

    def with_title(self, value: str):
        self.title = value
        return self

    def with_body(self, value: str):
        self.body = value
        return self

    def with_image(self, value: str):
        self.image = value
        return self

    def with_icon(self, value: str):
        self.icon = value
        return self

    def with_sound(self, value: str):
        self.sound = value
        return self

    def with_badge(self, value: int):
        self.badge = value
        return self

    def with_click_action(self, value: str):
        self.click_action = value
        return self

  