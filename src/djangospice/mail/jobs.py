from djangospice.queue import Job

from .message import MailMessage


class SendMail(Job):
    """
    Queueable email delivery job.
    """

    def __init__(self, message: MailMessage, *, user_id: str | None = None ):
        super().__init__(user_id=user_id)
        self.message = message

    def handle(self):
        """
        Reconstruct and send the email.
        """
        return self.message.send()

    