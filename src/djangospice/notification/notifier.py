from typing import Any, Callable, Iterable

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.db.models import QuerySet

from .notification import Notification
from .models import Notification as NotificationModel
from .models import NotificationDelivery
from .builder import NotificationBuilder
from .jobs import DeliverNotification
from .enums import Channel
from .publishers import notification_created


# Type aliases
UserType = AbstractUser | int | str
UserCollection = Iterable[UserType] | UserType | QuerySet[AbstractUser]

NotificationFactory = Callable[[], Notification]

NotificationInput = (
    Notification
    | type[Notification]
    | NotificationFactory
)


class Notifier:
    """
    Primary notification orchestration layer.

    Responsibilities:
        • Resolve recipients
        • Resolve notification instances
        • Route channels via preferences
        • Delegate persistence to Builder
        • Queue deliveries
        • Dispatch domain events
    """

    @classmethod
    def resolve_users(cls, users: UserCollection) -> QuerySet[AbstractUser]:
        User = get_user_model()
        if not users:
            return User.objects.none()

        if isinstance(users, QuerySet):
            return users

        if not isinstance(users, (list, tuple, set)):
            users = [users]

        ids = [
            user.pk if hasattr(user, "pk") else user
            for user in users
        ]

        return User.objects.filter(pk__in=ids)

    @classmethod
    def resolve_notification(cls, notification: NotificationInput, notification_kwargs: dict[str, Any] | None = None) -> Notification:
        """
        Resolve a notification instance from an instance, class, or factory.
        """
        kwargs = notification_kwargs or {}

        # Already instantiated
        if isinstance(notification, Notification):
            if kwargs:
                raise TypeError(
                    "notification_kwargs cannot be used with "
                    "a notification instance."
                )

            return notification

        # Notification class
        if isinstance(notification, type) and issubclass(notification, Notification):
            return notification(**kwargs)

        # Factory
        if callable(notification):
            if kwargs:
                raise TypeError(
                    "notification_kwargs cannot be used with "
                    "a notification factory. Pass arguments to the factory."
                )

            instance = notification()

            if not isinstance(instance, Notification):
                raise TypeError(
                    "Notification factory must return a "
                    "Notification instance."
                )

            return instance

        raise TypeError(
            "notification must be a Notification instance, "
            "Notification subclass, or factory."
        )

    @classmethod
    def create_deliveries(cls, notification_model: NotificationModel, channels: tuple[Channel, ...]) -> list[Any]:

        deliveries = []
        for channel in channels:
            delivery = NotificationDelivery.objects.create(
                notification=notification_model,
                channel=channel,
            )

            deliveries.append(delivery)

        return deliveries

    @classmethod
    def send(cls, users: UserCollection, notification: NotificationInput, actor: models.Model | None = None, target: models.Model | None = None, notification_kwargs: dict[str, Any] | None = None):
        """
        Creates notifications and schedules their delivery.

        Each recipient receives an independent Notification record,
        with delivery records created for the applicable channels.
        """

        # 1. Resolve notification definition.
        definition = cls.resolve_notification(
            notification,
            notification_kwargs=notification_kwargs,
        )

        # 2. Resolve recipients.
        recipients = cls.resolve_users(users)

        should_queue = getattr(definition, "should_queue", False)

        created = []

        for user in recipients:

            # 3. Resolve recipient-specific channels.
            channels = definition.channels(user)

            # 4. Create notification and delivery records atomically.
            with transaction.atomic():

                instance = NotificationBuilder.build(
                    user=user,
                    notification=definition,
                    actor=actor,
                    target=target,
                )

                created.append(instance)

                cls.create_deliveries(instance, channels)

                # 5. Schedule post-commit operations.
                transaction.on_commit(
                    lambda record=instance, queued=should_queue:
                    cls.dispatch_delivery(record, queued)
                )

        return created

    @classmethod
    def dispatch_delivery(cls, notification: Notification, should_queue: bool) -> None:
        """
        Executes notification lifecycle operations after commit.
        """

        try:
            # Dispatch notification-created event.
            notification_created(notification)

        finally:

            job = DeliverNotification(notification)

            if should_queue:
                job.dispatch()
            else:
                job.handle()
