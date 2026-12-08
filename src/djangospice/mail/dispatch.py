from datetime import datetime
from djangospice.queue.dispatcher import JobDispatcher
from djangospice.queue.options import DispatchOptions

from .jobs import SendMail
from .message import MailMessage


def dispatch(
    message: MailMessage,
    *,
    queue: str | None = None,
    priority: int | None = None,
    countdown: int | None = None,
    eta: datetime | None = None,
    user_id: str | None = None,
):
    """
    Dispatch an email through the Djangospice queue subsystem.

    countdown:
        Delay delivery by a number of seconds.

    eta:
        Schedule delivery for a specific datetime.
    """

    job = SendMail(
        message=message,
        user_id=user_id,
    )

    options = DispatchOptions(
        queue=queue,
        priority=priority,
        countdown=countdown,
        eta=eta,
    )

    return JobDispatcher.dispatch(
        job=job,
        options=options,
    )
