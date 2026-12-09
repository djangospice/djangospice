from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="djangospice.schedule.dispatch", ignore_result=False)
def dispatch_scheduled_tasks():
    """
    Run one scheduler dispatch cycle.

    Celery Beat periodically invokes this task.

    """

    from djangospice.scheduler.runtime import get_scheduler_dispatcher

    dispatcher = get_scheduler_dispatcher()

    dispatcher.dispatch()

