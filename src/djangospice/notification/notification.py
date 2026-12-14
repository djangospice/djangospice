from functools import cached_property

from djangospice.core.serializable import Serializable

from .enums import (
    Channel,
    NotificationLevel,
)
from .messages import (
    DatabaseMessage,
    MailMessage,
    PushMessage,
    SMSMessage,
)


class Notification:
    """
    Base business notification.

    A notification represents a business event and is responsible
    for building channel-specific messages. Delivery, persistence, and retries.

    """
    suffix = "Notification"
    level: NotificationLevel = NotificationLevel.INFO
    category: str | None = None


    @cached_property
    def type(self) -> str:
        return f"{self.__class__.__module__}.{self.__class__.__name__}"


    def channels(self, user) -> tuple[Channel, ...]:
        """
        Define the default delivery channels for this notification.

        Args:
            user (AbstractUser): The recipient of the notification.

        Returns:
            tuple[Channel, ...]: A tuple of supported channels.
        """
        return (
            Channel.MAIL,
        )

    def supports(self, channel: Channel, user) -> bool:
        """
        Check if the notification supports delivery via the specified channel.

        Args:
            channel (Channel): The channel to check.
            user (AbstractUser): The recipient of the notification.

        Returns:
            bool: True if the channel is supported, False otherwise.
        """
        return channel in self.channels(user)

    def to_message(self, channel: Channel, user) -> Serializable | None:
        """
        Dynamically route to the correct message builder based on the channel.

        Args:
            channel (Channel): The target delivery channel.
            user (AbstractUser): The recipient of the notification.

        Returns:
            Message | None: The constructed message object if supported, otherwise None.
        """
        method_name = f"to_{channel.value}"
        method = getattr(self, method_name, None)
        
        # Ensure the attribute actually exists and is a method before calling
        if method and callable(method):
            return method(user)
            
        return None

    # ------------------------------------------------------------------
    # Channel-specific builders
    # ------------------------------------------------------------------

    def to_database(self, user) -> DatabaseMessage:
        """
        Build a database message for in-app or persistent notifications.
        
        Must be implemented by subclasses.

        Args:
            user (AbstractUser): The recipient of the notification.

        Returns:
            DatabaseMessage: The constructed database message payload.
        """
        return None

    def to_mail(self, user) -> MailMessage | None:
        """Build a mail message payload."""
        return None

    def to_sms(self, user) -> SMSMessage | None:
        """Build an SMS message payload."""
        return None

    def to_push(self, user) -> PushMessage | None:
        """Build a mobile push notification payload."""
        return None

    def notify(self, users):
        from .notifier import Notifier
        return Notifier.send(users=users, notification=self)
