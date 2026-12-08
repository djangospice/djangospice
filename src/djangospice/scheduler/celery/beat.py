from __future__ import annotations

from celery import current_app


DEFAULT_SCHEDULER_INTERVAL = 60
DEFAULT_SCHEDULER_QUEUE = "djangospice_schedule"

SCHEDULER_TASK_NAME = "djangospice.schedule.dispatch"
SCHEDULER_BEAT_ENTRY = "djangospice-schedule"


def get_celery_app(app=None):
    return app if app is not None else current_app


def register_scheduler_beat(
    app=None,
    *,
    interval: int = DEFAULT_SCHEDULER_INTERVAL,
    entry_name: str = SCHEDULER_BEAT_ENTRY,
    task_name: str = SCHEDULER_TASK_NAME,
    queue: str = DEFAULT_SCHEDULER_QUEUE,
) -> None:
    if interval <= 0:
        raise ValueError("Scheduler heartbeat interval must be greater than zero.")

    celery_app = get_celery_app(app)

    schedule = dict(celery_app.conf.beat_schedule or {})

    schedule[entry_name] = {
        "task": task_name,
        "schedule": interval,
        "options": {
            "queue": queue,
        },
    }

    celery_app.conf.beat_schedule = schedule


def unregister_scheduler_beat(
    app=None,
    *,
    entry_name: str = SCHEDULER_BEAT_ENTRY,
) -> None:
    celery_app = get_celery_app(app)

    schedule = dict(celery_app.conf.beat_schedule or {})
    schedule.pop(entry_name, None)

    celery_app.conf.beat_schedule = schedule