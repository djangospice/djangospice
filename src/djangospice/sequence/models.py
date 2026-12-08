
from django.db import models
from django.db.models import Q

from .definitions import SequenceDefinition
from .enums import Backend, Vendor


class SequenceRecord(models.Model):
    """
    Persistent definition of a Djangospice sequence.

    Each record belongs to a Django database alias. The same logical
    sequence can therefore exist independently in multiple databases.
    """


    # Sequence identity
    database_alias = models.CharField(
        max_length=64,
        default="default",
    )

    sequence_key = models.CharField(
        max_length=SequenceDefinition.KEY_MAX_LENGTH,
    )

    name = models.CharField(
        max_length=SequenceDefinition.NAME_MAX_LENGTH,
    )

    scope = models.CharField(
        max_length=SequenceDefinition.SCOPE_MAX_LENGTH,
        blank=True,
        default="",
    )

    # Requested and resolved backend configuration
    requested_backend = models.CharField(
        max_length=20,
        default="auto",
    )

    backend = models.CharField(
        max_length=20,
        choices=Backend.choices,
    )

    vendor = models.CharField(
        max_length=20,
        choices=Vendor.choices,
        default=Vendor.OTHER,
    )

    # Sequence configuration
    start = models.PositiveBigIntegerField(default=1)

    increment = models.PositiveBigIntegerField(default=1)

    min_value = models.PositiveBigIntegerField(default=1)

    max_value = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )

    cycle = models.BooleanField(default=False)

    cache = models.PositiveIntegerField(default=1)

    # Lifecycle information
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Sequence Definition"
        verbose_name_plural = "Sequence Definitions"

        ordering = ["database_alias", "name", "scope"]

        constraints = [
            models.UniqueConstraint(
                fields=["database_alias", "sequence_key"],
                name="djsp_seq_db_key_uniq",
            ),
            models.CheckConstraint(
                condition=Q(start__gte=1),
                name="djsp_seq_start_positive",
            ),
            models.CheckConstraint(
                condition=Q(increment__gte=1),
                name="djsp_seq_increment_positive",
            ),
            models.CheckConstraint(
                condition=Q(min_value__gte=1),
                name="djsp_seq_min_positive",
            ),
            models.CheckConstraint(
                condition=Q(cache__gte=1),
                name="djsp_seq_cache_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(max_value__isnull=True)
                    | Q(max_value__gte=models.F("start"))
                ),
                name="djsp_seq_max_valid",
            ),
        ]

        indexes = [
            models.Index(
                fields=["name", "scope"],
                name="djsp_seq_name_scope_idx",
            ),
            models.Index(
                fields=["database_alias", "is_active"],
                name="djsp_seq_db_active_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.database_alias}:{self.sequence_key}"
        )


class SequenceState(models.Model):
    """
    Allocation state for a persistent sequence definition.

    Counter backends use current_value to coordinate allocations.

    Native backends maintain their allocation state inside the
    database sequence object itself.
    """

    sequence = models.OneToOneField(
        SequenceRecord,
        on_delete=models.CASCADE,
        related_name="state",
    )

    # NULL means no value has been allocated yet.
    current_value = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        default=None,
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Sequence State"
        verbose_name_plural = "Sequence States"

    def __str__(self):
        return (
            f"{self.sequence.sequence_key}: "
            f"{self.current_value}"
        )

    @property
    def has_allocated(self):
        return self.current_value is not None

