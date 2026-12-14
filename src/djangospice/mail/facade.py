
from .mailable import Mailable
from .pending import PendingMail



class Mail:
    """
    Public Djangospice Mail facade.
    """

    @staticmethod
    def to(recipients):
        return PendingMail(recipients)

    @staticmethod
    def cc(recipients):
        return PendingMail().cc(recipients)

    @staticmethod
    def bcc(recipients):
        return PendingMail().bcc(recipients)

    @staticmethod
    def send(mailable: Mailable, recipients=None, fail_silently: bool = False):
        """
        Send a Mailable directly.
        """
        if not isinstance(mailable, Mailable):
            raise TypeError("Mail.send() expects a Mailable instance.")

        return PendingMail(recipients).send(
            mailable,
            fail_silently=fail_silently,
        )

    @staticmethod
    def queue(mailable: Mailable, recipients=None, **options):
        return PendingMail(recipients).queue(
            mailable,
            **options,
        )

