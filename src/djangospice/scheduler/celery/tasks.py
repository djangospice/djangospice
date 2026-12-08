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

    report = dispatcher.dispatch()

    # logger.info(
    #     "Scheduler cycle completed: evaluated=%s due=%s "
    #     "dispatched=%s skipped=%s failed=%s",
    #     report.evaluated,
    #     report.due,
    #     report.dispatched,
    #     report.skipped,
    #     report.failed,
    # )

    # return {
    #     "evaluated": report.evaluated,
    #     "due": report.due,
    #     "dispatched": report.dispatched,
    #     "skipped": report.skipped,
    #     "failed": report.failed,
    # }


