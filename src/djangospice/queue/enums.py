from django.db.models import TextChoices

class JobStatus(TextChoices):
    PENDING = "pending", "Pending"
    STARTED = "started", "Started"
    PROGRESS = "progress", "Progress"
    SUCCESS = "success", "Success"
    FAILURE = "failure", "Failure"
    RETRY = "retry", "Retry"
    CANCELLED = "cancelled", "Cancelled"
    CANCELLING = "cancelling", "Cancelling"
    DISPATCH_FAILED = "dispatch_failed", "Dispatch Failed"


class JobEvent(TextChoices):
    PENDING = "job_pending"
    STARTED = "job_started"
    PROGRESSED = "job_progressed"
    COMPLETED = "job_completed"
    FAILED = "job_failed"
    RETRIED = "job_retried"