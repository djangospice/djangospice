from django.db import models


class ScheduleType(models.TextChoices):
    JOB = "Job", "job"
    COMMAND = "Command", "Command"
    CALL = "Call", "call"
