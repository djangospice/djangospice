from django.dispatch import Signal


job_dispatched = Signal()

job_started = Signal()

job_progressed = Signal()

job_retrying = Signal()

job_completed = Signal()

job_failed = Signal()

job_cancelled = Signal()

job_dispatch_failed = Signal()