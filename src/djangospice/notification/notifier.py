
from __future__ import annotations

from functools import partial
from typing import Any, Callable, Iterable, TypeAlias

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
UserType: TypeAlias = AbstractUser | int | str
UserCollection: TypeAlias = (
    UserType
    | Iterable[UserType]
    | QuerySet
)

NotificationFactory: TypeAlias = Callable[[], Notification]

NotificationInput: TypeAlias = (
    Notification
    | type[Notification]
    | NotificationFactory
)


class Notifier:
    """
    Primary notification orchestration layer.

    Responsibilities:
        - Resolve recipients.
        - Resolve notification instances.
        - Route channels via preferences.
        - Delegate persistence to Builder.
        - Bulk-create delivery records.
        - Schedule delivery after transaction commit.
        - Dispatch domain events.
    """

    BATCH_SIZE = 1000

    # ---------------------------------------------------------
    # Recipient resolution
    # ---------------------------------------------------------

    @classmethod
    def resolve_users(cls, users: UserCollection) -> QuerySet:

        User = get_user_model()

        if users is None:
            return User.objects.none()

        if isinstance(users, QuerySet):
            return users

        if isinstance(users, (str, bytes, AbstractUser)):
            users = (users,)

        elif not isinstance(users, Iterable):
            users = (users,)

        user_ids = [
            user.pk if isinstance(user, User) else user
            for user in users
        ]

        if not user_ids:
            return User.objects.none()

        return User.objects.filter(pk__in=user_ids)

    # ---------------------------------------------------------
    # Notification resolution
    # ---------------------------------------------------------

    @classmethod
    def resolve_notification(cls, notification: NotificationInput, notification_kwargs: dict[str, Any] | None = None ) -> Notification:

        kwargs = notification_kwargs or {}

        if isinstance(notification, Notification):
            if kwargs:
                raise TypeError(
                    "notification_kwargs cannot be used with "
                    "a notification instance."
                )

            return notification

        if (
            isinstance(notification, type)
            and issubclass(notification, Notification)
        ):
            return notification(**kwargs)

        if callable(notification):
            if kwargs:
                raise TypeError(
                    "notification_kwargs cannot be used with "
                    "a notification factory."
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

    # ---------------------------------------------------------
    # Delivery persistence
    # ---------------------------------------------------------

    @classmethod
    def create_deliveries(cls, notification: NotificationModel, channels: Iterable[Channel]) -> list[NotificationDelivery]:

        return [
            NotificationDelivery(
                notification=notification,
                channel=channel,
            )
            for channel in channels
        ]

    @classmethod
    def bulk_create_deliveries(cls, deliveries: list[NotificationDelivery]) -> None:

        if not deliveries:
            return

        NotificationDelivery.objects.bulk_create(
            deliveries,
            batch_size=cls.BATCH_SIZE,
        )

    # ---------------------------------------------------------
    # Delivery dispatching
    # ---------------------------------------------------------

    @classmethod
    def dispatch_delivery(cls, notification: NotificationModel ) -> None:
        """
        Schedule notification lifecycle operations after commit.
        """

        transaction.on_commit(
            partial(cls._dispatch_delivery, notification)
        )

    @classmethod
    def _dispatch_delivery(cls, notification: NotificationModel) -> None:
        """
        Execute notification lifecycle operations after commit.
        """

        notification_created(notification)

        DeliverNotification(notification).dispatch()

    # ---------------------------------------------------------
    # Notification orchestration
    # ---------------------------------------------------------

    @classmethod
    def send(cls, users: UserCollection, notification: NotificationInput, actor: models.Model | None = None, target: models.Model | None = None, notification_kwargs: dict[str, Any] | None = None) -> list[NotificationModel]:

        definition = cls.resolve_notification(
            notification,
            notification_kwargs=notification_kwargs,
        )

        recipients = cls.resolve_users(users)

        if not recipients.exists():
            return []

        created = []

        with transaction.atomic():

            for user in recipients.iterator(chunk_size=cls.BATCH_SIZE):
                channels = definition.channels(user)

                instance = NotificationBuilder.build(
                    user=user,
                    notification=definition,
                    actor=actor,
                    target=target,
                )

                created.append(instance)

                # Persist deliveries before scheduling dispatch.
                deliveries = cls.create_deliveries(instance, channels)

                cls.bulk_create_deliveries(deliveries)

                # Execute only after successful transaction commit.
                cls.dispatch_delivery(instance)

        return created
