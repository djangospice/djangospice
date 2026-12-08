
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from django.utils import timezone as django_timezone

from .adapters import AdapterRegistry
from .definition import TaskDefinition
from .dispatch import (
    DispatchContext,
    DispatchFailure,
    DispatchReport,
    DispatchResult,
)
from .registry import ScheduleRegistry
from .runner import ScheduleRunner


logger = logging.getLogger(__name__)


class SchedulerDispatcher:
    """
    Evaluates scheduled task definitions and dispatches eligible tasks.

    The dispatcher is independent of Celery. Celery Beat invokes it
    through the scheduler integration layer.
    """

    def __init__(self, *, registry: ScheduleRegistry | None = None, adapters: AdapterRegistry | None = None, continue_on_error: bool = True):
        self.registry = (
            registry if registry is not None else ScheduleRegistry()
        )

        self.adapters = (
            adapters if adapters is not None else AdapterRegistry()
        )

        self.continue_on_error = continue_on_error

        self.runner = ScheduleRunner(self.registry)

    def register_adapter(self, adapter: Any, *, replace: bool = False) -> None:
        self.adapters.register(adapter, replace=replace)

    def unregister_adapter(self, schedule_type: str) -> None:
        self.adapters.unregister(schedule_type)

    def dispatch(self, now: datetime | None = None) -> DispatchReport:
        evaluated_at = now or django_timezone.now()

        if evaluated_at.tzinfo is None:
            raise ValueError(
                "SchedulerDispatcher requires a timezone-aware datetime."
            )

        # Evaluate all registered definitions against the same instant.
        evaluations = self.runner.evaluate(evaluated_at)

        # Only definitions that are both due and eligible are dispatched.
        due_evaluations = tuple(
            evaluation
            for evaluation in evaluations
            if evaluation.due and evaluation.eligible
        )

        report = DispatchReport(
            evaluated_at=evaluated_at,
            evaluated=len(evaluations),
            due=len(due_evaluations),
        )

        for evaluation in due_evaluations:
            definition = evaluation.definition

            try:
                result = self._dispatch_definition(
                    definition=definition,
                    scheduled_at=evaluated_at,
                )

                if result is None:
                    report.skipped += 1
                    continue

                report.results.append(result)

                if result.dispatched:
                    report.dispatched += 1
                else:
                    report.skipped += 1

            except Exception as exc:
                context = None

                try:
                    context = DispatchContext.for_occurrence(
                        definition,
                        evaluated_at,
                    )
                except Exception:
                    logger.exception(
                        "Could not create dispatch context for schedule '%s'.",
                        definition.key,
                    )

                failure = DispatchFailure(
                    task_key=definition.key,
                    occurrence_key=(
                        context.occurrence_key if context else None
                    ),
                    exception=exc,
                )

                report.failures.append(failure)

                logger.exception(
                    "Failed to dispatch scheduled task '%s'.",
                    definition.key,
                )

                if not self.continue_on_error:
                    raise

        return report

    def _dispatch_definition(self,*, definition: TaskDefinition, scheduled_at: datetime) -> DispatchResult | None:
        """
        Dispatch one scheduled definition through its registered adapter.
        """

        if not definition.enabled:
            return None

        context = DispatchContext.for_occurrence(
            definition,
            scheduled_at,
        )

        adapter = self.adapters.get(definition.schedule_type)

        adapter.validate(definition)

        return adapter.dispatch(
            definition,
            context,
        )
