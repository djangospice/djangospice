from djangospice.core.serializable import Serializable


class SMSMessage(Serializable):

    def __init__(
        self,
        *,
        body: str = "",
        sender: str | None = None,
    ):
        self.body = body
        self.sender = sender

    def with_body(self, value: str):
        self.body = value
        return self

    def with_sender(self, value: str):
        self.sender = value
        return self

