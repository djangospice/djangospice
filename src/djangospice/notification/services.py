import logging

from django.db import transaction
from django.utils import timezone
from .channels import NotificationChannel
from .registry import NOTIFICATION_CHANNELS
from .enums import DeliveryStatus
from .models import NotificationDelivery


logger = logging.getLogger(__name__)


class DeliveryService:
    """
    Handles notification delivery through individual channels.
    """

    def deliver(self, delivery: NotificationDelivery) -> bool:
        """
        Execute a notification delivery.

        Returns:
            bool: True if delivery was successful, False otherwise.
        """

        # Resolve provider.
        provider_cls = NOTIFICATION_CHANNELS.get(delivery.channel)

        if (not isinstance(provider_cls, type) or not issubclass(provider_cls, NotificationChannel)):
            error = (
                f"No valid provider configured for channel "
                f"'{delivery.channel}'."
            )

            logger.error(error)
            self._mark_failed(delivery, error)
            return False

        # Claim delivery.
        try:
            self._claim(delivery)

        except ValueError:
            logger.info(
                "Delivery %s is not eligible for processing.",
                delivery.pk,
            )
            return False

        try:
            provider = provider_cls()

            notification = delivery.notification

            result = provider.send(
                user=notification.recipient,
                notification=notification,
            )

            metadata = (
                result if isinstance(result, dict) else None
            )

            delivery.mark_sent(metadata=metadata)

            logger.info(
                "Notification delivery %s sent through %s.",
                delivery.pk,
                delivery.channel,
            )

            return True

        except Exception as exc:
            logger.exception(
                "Notification delivery %s failed through %s.",
                delivery.pk,
                delivery.channel,
            )

            self._mark_failed(delivery, exc)
            return False

    def _claim(self, delivery: NotificationDelivery) -> None:
        """
        Atomically claim a delivery for processing.
        """

        with transaction.atomic():
            record = (
                NotificationDelivery.objects
                .select_for_update()
                .get(pk=delivery.pk)
            )

            if record.status == DeliveryStatus.FAILED:
                if not record.can_retry():
                    raise ValueError("Maximum attempts exceeded.")

            elif record.status != DeliveryStatus.PENDING:
                raise ValueError("Delivery is not pending.")

            record.status = DeliveryStatus.PROCESSING
            record.attempts += 1
            record.last_attempt_at = timezone.now()

            record.save(
                update_fields=[
                    "status",
                    "attempts",
                    "last_attempt_at",
                ]
            )

            delivery.refresh_from_db()

    def _mark_failed(self, delivery: NotificationDelivery, error: str | Exception) -> None:
        """
        Record delivery failure.
        """

        try:
            delivery.refresh_from_db()

            if delivery.status == DeliveryStatus.PROCESSING:
                delivery.mark_failed(error)

        except Exception:
            logger.exception(
                "Could not update failed delivery %s.",
                delivery.pk,
            )
