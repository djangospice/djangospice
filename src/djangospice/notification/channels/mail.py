import logging

from django.contrib.auth.models import AbstractUser

from djangospice.notification.channels import NotificationChannel
from djangospice.notification.enums import Channel
from djangospice.notification.models import Notification
from djangospice.notification.messages import MailMessage


logger = logging.getLogger(__name__)


class MailChannel(NotificationChannel[MailMessage]):
    """Delivers notifications via Mail."""

    channel = Channel.MAIL

    def send(self, notification: Notification, *, user: AbstractUser = None):
        message = self.message(notification)

        if not message:
            return None

        message.send()

 