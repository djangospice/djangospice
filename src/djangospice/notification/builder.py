
from __future__ import annotations

from urllib.parse import (
    parse_qsl,
    urlencode,
    urlsplit,
    urlunsplit,
)

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models

from djangospice.exec.actions import Action

from .messages import DatabaseMessage
from .actionable import Actionable
from .notification import Notification
from .models import Notification as NotificationModel
from .models import NotificationAction


class NotificationBuilder:
    """
    Responsible for constructing and persisting notifications
    and their executable actions.
    """

    # ---------------------------------------------------------
    # Action URL
    # ---------------------------------------------------------

    @staticmethod
    def _append_notification_id(url: str, notification_id: int) -> str:
        """
        Add or replace the notification ID in an action URL.
        """

        parts = urlsplit(url)

        query = [
            (key, value)
            for key, value in parse_qsl(
                parts.query,
                keep_blank_values=True,
            )
            if key != "notification_id"
        ]

        query.append((
            "notification_id",
            str(notification_id),
        ))

        return urlunsplit((
            parts.scheme,
            parts.netloc,
            parts.path,
            urlencode(query),
            parts.fragment,
        ))

    # ---------------------------------------------------------
    # Action resolution
    # ---------------------------------------------------------

    @staticmethod
    def _resolve_actions(notification: Notification, message: DatabaseMessage ) -> list[Action]:
        """
        Resolve and validate executable notification actions.
        """

        if not isinstance(notification, Actionable):
            return []

        actions = [
            *notification.get_actions(),
            *message.get_actions(),
        ]

        seen: set[str] = set()
        duplicates: set[str] = set()

        for action in actions:
            if action.name in seen:
                duplicates.add(action.name)

            seen.add(action.name)

        if duplicates:
            raise ValidationError({
                "actions": (
                    "Duplicate notification action names: "
                    + ", ".join(sorted(duplicates))
                )
            })

        return actions

    # ---------------------------------------------------------
    # Persistence
    # ---------------------------------------------------------

    @classmethod
    def _create_notification(cls, user: AbstractUser,notification: Notification, message: DatabaseMessage, actor: models.Model | None = None, target: models.Model | None = None ) -> NotificationModel:

        return NotificationModel.objects.create(
            recipient=user,
            actor=actor if actor is not None else user,
            target=target,
            verb=message.title,
            description=message.body,
            level=getattr(
                notification.level,
                "value",
                notification.level,
            ),
            data={
                "type": notification.type,
                "category": notification.category,
                "url": message.url,
                "icon": message.icon,
                "image": message.image,
            },
        )

    @classmethod
    def _create_actions(cls, notification: NotificationModel, actions: list[Action]) -> None:
        """
        Persist notification actions efficiently.
        """

        if not actions:
            return

        notification_id = notification.pk

        NotificationAction.objects.bulk_create(
            [
                NotificationAction(
                    notification=notification,
                    key=f"{action.name}_{notification_id}",
                    name=action.name,
                    url=cls._append_notification_id(
                        action.url,
                        notification_id,
                    ),
                    label=action.label,
                    icon=action.icon or "",
                    method=action.method,
                    style=action.style,
                    status=action.status,
                    attributes=action.attributes,
                )
                for action in actions
            ]
        )

    # ---------------------------------------------------------
    # Public API
    # ---------------------------------------------------------

    @classmethod
    def build(cls, user: AbstractUser, notification: Notification, actor: models.Model | None = None, target: models.Model | None = None) -> NotificationModel:
        """
        Build and persist a notification with its executable actions.

        Transaction management is delegated to the caller.
        """

        message = notification.to_database(user)

        actions = cls._resolve_actions(
            notification,
            message,
        )

        instance = cls._create_notification(
            user=user,
            notification=notification,
            message=message,
            actor=actor,
            target=target,
        )

        cls._create_actions(
            notification=instance,
            actions=actions,
        )

        return instance
