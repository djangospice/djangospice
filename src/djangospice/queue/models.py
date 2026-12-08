from __future__ import annotations

from djangospice.db.models import BaseModel
from django.db import models

from .enums import JobStatus


class Job(BaseModel):
    """Persistent record of a dispatched job."""

    job_name = models.CharField(max_length=255)
    job_path = models.CharField(max_length=512)

    status = models.CharField(
        max_length=32,
        choices=JobStatus.choices,
        default=JobStatus.PENDING,
        db_index=True,
    )

    # Idempotency
    scope = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    key = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )
    fingerprint = models.CharField(
        max_length=64,
        blank=True,
    )

    # Execution control
    cancelled = models.BooleanField(default=False)
    retry_count = models.PositiveIntegerField(default=0)

    # Failure information
    error = models.TextField(blank=True)
    traceback = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Job"
        verbose_name_plural = "jobs"
        indexes = [
            models.Index(fields=["status", "created"]),
            models.Index(fields=["job_name", "created"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["scope", "key"],
                name="job_unique_key",
            ),
        ]

    def __str__(self):
        return f"{self.job_name} [{self.id}]"