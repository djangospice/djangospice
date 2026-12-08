
from typing import Any, Mapping, Optional

from .message import MailMessage


class Mailable:
    """
    Base class for reusable email messages.
    """

    def __init__(self):
        self._message = MailMessage()

    def build(self):
        """
        Configure the email message.

        Override this method in subclasses.
        """
        return self

    def subject(self, subject: str):
        self._message.subject(subject)
        return self

    def text(self, content: str):
        self._message.text(content)
        return self

    def html(self, content: str):
        self._message.html(content)
        return self

    def template(self, template_name: str, context: Optional[Mapping[str, Any]] = None,  *, using: Optional[str] = None):
        self._message.template(
            template_name,
            context,
            using=using,
        )
        return self

    def subject_template(self, template_name: str, context: Optional[Mapping[str, Any]] = None, *,  using: Optional[str]):
        self._message.subject_template(
            template_name,
            context,
            using=using,
        )
        return self

    def attach(self, path_or_name: str, content: Optional[bytes] = None, mimetype: Optional[str] = None):
        self._message.attach(
            path_or_name,
            content,
            mimetype,
        )
        return self

    def header(self, name: str, value: str):
        self._message.header(name, value)
        return self

    def headers(self, headers: Mapping[str, str]):
        self._message.headers(headers)
        return self

    def from_(self, address: str, name: Optional[str] = None):
        self._message.from_(address, name)
        return self

    def reply_to(self, recipients):
        self._message.reply_to(recipients)
        return self

    def to_message(self) -> MailMessage:
        """
        Build and return the underlying MailMessage.
        """
        result = self.build()

        if isinstance(result, MailMessage):
            return result

        if isinstance(result, Mailable):
            return result._message

        raise TypeError(
            f"{self.__class__.__name__}.build() must return "
            "a Mailable, MailMessage, or None-compatible self."
        )
