
from typing import Any

from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from djangospice.db.models import BaseModel
from djangospice.notification.enums import Channel, DeliveryStatus

from .notification import Notification


class NotificationDelivery(BaseModel):
    """
    Tracks the delivery lifecycle of a notification through
    an individual delivery channel.
    """

    notification = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name="deliveries",
    )

    channel = models.CharField(
        max_length=100,
        choices=Channel.choices,
    )

    status = models.CharField(
        max_length=50,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
    )

    provider = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="The provider used (Twilio, SendGrid, FCM, etc.).",
    )

    # Retry state
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=5)

    # Timestamps
    sent_at = models.DateTimeField(blank=True, null=True)
    delivered_at = models.DateTimeField(blank=True, null=True)
    read_at = models.DateTimeField(blank=True, null=True)
    last_attempt_at = models.DateTimeField(blank=True, null=True)

    # Diagnostics
    error = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-created",)

        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["channel", "status"]),
            models.Index(fields=["notification", "channel"]),
        ]


    def __str__(self) -> str:
        return f"{self.notification_id} [{self.channel}] {self.status}"

    # ---------------------------------------------------------
    # State properties
    # ---------------------------------------------------------

    def is_pending(self) -> bool:
        return self.status == DeliveryStatus.PENDING

    def is_processing(self) -> bool:
        return self.status == DeliveryStatus.PROCESSING

    def is_failed(self) -> bool:
        return self.status == DeliveryStatus.FAILED

    def is_sent(self) -> bool:
        return self.status in {
            DeliveryStatus.SENT,
            DeliveryStatus.DELIVERED,
            DeliveryStatus.READ,
        }

    def is_delivered(self) -> bool:
        return self.status in {
            DeliveryStatus.DELIVERED,
            DeliveryStatus.READ,
        }

    def is_read(self) -> bool:
        return self.status == DeliveryStatus.READ

    def is_cancelled(self) -> bool:
        return self.status == DeliveryStatus.CANCELLED

    def can_retry(self) -> bool:
        return (
            self.status == DeliveryStatus.FAILED
            and self.attempts < self.max_attempts
        )

    # ---------------------------------------------------------
    # Internal state transition
    # ---------------------------------------------------------

    def _transition(self, *, allowed: tuple, status: str, update_fields: tuple, metadata: dict[str, Any] | None = None, **changes: Any) -> None:
        """
        Performs an atomic delivery state transition.

        Locks the delivery record to prevent concurrent workers
        from overwriting each other's state changes.
        """

        with transaction.atomic():
            delivery = type(self).objects.select_for_update().get(
                pk=self.pk
            )

            if delivery.status not in allowed:
                raise ValueError(
                    f"Invalid delivery transition: "
                    f"{delivery.status} -> {status}"
                )

            delivery.status = status

            for field, value in changes.items():
                setattr(delivery, field, value)

            if metadata:
                delivery.metadata = {
                    **(delivery.metadata or {}),
                    **metadata,
                }

            fields = list(update_fields)

            if metadata:
                fields.append("metadata")

            delivery.save(update_fields=list(dict.fromkeys(fields)))

            self.refresh_from_db()

    # ---------------------------------------------------------
    # Lifecycle methods
    # ---------------------------------------------------------

    def mark_processing(self) -> None:
        """
        Claims a delivery for processing and increments attempts.
        """

        with transaction.atomic():
            delivery = type(self).objects.select_for_update().get(
                pk=self.pk
            )

            if delivery.status not in {
                DeliveryStatus.PENDING,
                DeliveryStatus.FAILED,
            }:
                raise ValueError(
                    f"Cannot process delivery in state "
                    f"{delivery.status}."
                )

            if delivery.attempts >= delivery.max_attempts:
                raise ValueError("Maximum delivery attempts exceeded.")

            delivery.status = DeliveryStatus.PROCESSING
            delivery.attempts += 1
            delivery.last_attempt_at = timezone.now()

            delivery.save(
                update_fields=[
                    "status",
                    "attempts",
                    "last_attempt_at",
                ]
            )

            self.refresh_from_db()

    def mark_sent(self, *,  metadata: dict[str, Any] | None = None) -> None:

        self._transition(
            allowed=(DeliveryStatus.PROCESSING,),
            status=DeliveryStatus.SENT,
            update_fields=(
                "status",
                "sent_at",
                "metadata",
            ),
            sent_at=timezone.now(),
            metadata=metadata,
        )

    def mark_delivered(self, metadata: dict[str, Any] | None = None) -> None:

        self._transition(
            allowed=(DeliveryStatus.SENT,),
            status=DeliveryStatus.DELIVERED,
            update_fields=("status", "delivered_at", "metadata"),
            delivered_at=timezone.now(),
            metadata=metadata,
        )

    def mark_read(self) -> None:

        self._transition(
            allowed=(DeliveryStatus.DELIVERED,),
            status=DeliveryStatus.READ,
            update_fields=("status", "read_at"),
            read_at=timezone.now(),
        )

    def mark_failed(self, error: str | Exception, metadata: dict[str, Any] | None = None) -> None:

        self._transition(
            allowed=(DeliveryStatus.PROCESSING,),
            status=DeliveryStatus.FAILED,
            update_fields=("status", "error", "metadata"),
            error=str(error),
            metadata=metadata,
        )

    def mark_cancelled(self) -> None:

        self._transition(
            allowed=(
                DeliveryStatus.PENDING,
                DeliveryStatus.FAILED,
            ),
            status=DeliveryStatus.CANCELLED,
            update_fields=("status",),
        )

    # ---------------------------------------------------------
    # Metadata and diagnostics
    # ---------------------------------------------------------

    def add_metadata(self, **kwargs: Any) -> None:
        with transaction.atomic():
            delivery = type(self).objects.select_for_update().get(
                pk=self.pk
            )

            delivery.metadata = {
                **(delivery.metadata or {}),
                **kwargs,
            }

            delivery.save(update_fields=["metadata"])
            self.refresh_from_db()

    def clear_error(self) -> None:
        self._transition(
            allowed=(self.status,),
            status=self.status,
            update_fields=("error",),
            error="",
        )
