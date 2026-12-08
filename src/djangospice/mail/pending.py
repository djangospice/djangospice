from datetime import datetime
from typing import Optional

from .message import MailMessage
from .mailable import Mailable
from .dispatch import dispatch


class PendingMail(MailMessage):
    """
    Pending email operation.

    Supports synchronous, queued, delayed and scheduled delivery.
    """

    def _resolve_message(self, mailable: Optional[Mailable] = None) -> MailMessage:

        if mailable is None:
            return self

        if isinstance(mailable, Mailable):
            message = mailable.to_message()
        elif isinstance(mailable, MailMessage):
            message = mailable
        else:
            raise TypeError("Expected a Mailable or MailMessage instance.")

        # Recipients belong to the pending mail operation.
        message._to = list(self._to)
        message._cc = list(self._cc)
        message._bcc = list(self._bcc)

        if self._reply_to:
            message._reply_to = list(self._reply_to)

        if self._from_email:
            message._from_email = self._from_email

        return message

    def send(self, mailable: Optional[Mailable] = None, fail_silently: bool = False):
        """
        Send immediately using Django's configured email backend.
        """
        message = self._resolve_message(mailable)

        return message.send(fail_silently=fail_silently)

    def queue(self, mailable: Optional[Mailable] = None, *, queue: str | None = None, priority: int | None = None, user_id: str | None = None):
        """
        Dispatch email for background delivery.
        """
        message = self._resolve_message(mailable)

        return dispatch(
            message,
            queue=queue,
            priority=priority,
            user_id=user_id,
        )

    def later(self,delay: int, mailable: Optional[Mailable] = None, *, queue: str | None = None, priority: int | None = None, user_id: str | None = None):
        """
        Dispatch email for delivery after a delay in seconds.
        """
        if delay < 0:
            raise ValueError("Mail delay cannot be negative.")

        message = self._resolve_message(mailable)

        return dispatch(
            message,
            queue=queue,
            priority=priority,
            countdown=delay,
            user_id=user_id,
        )

    def send_at(self, when: datetime, mailable: Optional[Mailable] = None, *, queue: str | None = None, priority: int | None = None, user_id: str | None = None):
        """
        Schedule email delivery at a specific datetime.
        """
        if not isinstance(when, datetime):
            raise TypeError("when must be a datetime instance.")

        message = self._resolve_message(mailable)

        return dispatch(
            message,
            queue=queue,
            priority=priority,
            eta=when,
            user_id=user_id,
        )
    


