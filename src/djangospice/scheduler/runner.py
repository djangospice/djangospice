
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

from django.utils import timezone as django_timezone

from .definition import TaskDefinition
from .exceptions import ScheduleConditionError
from .expressions import is_due
from .registry import ScheduleRegistry, registry
from .timezone import get_timezone


@dataclass(frozen=True, slots=True)
class ScheduleEvaluation:
    """Result of evaluating one scheduled task definition."""

    definition: TaskDefinition
    due: bool
    eligible: bool
    reason: str


class ScheduleRunner:
    """
    Evaluates schedule definitions without dispatching or executing them.

    The runner is responsible only for determining whether scheduled
    definitions are due and whether their execution conditions are met.
    """

    def __init__(self, schedule_registry: ScheduleRegistry | None = None):
        self.registry = (
            schedule_registry
            if schedule_registry is not None
            else registry
        )

    def evaluate(self, now: datetime | None = None, definitions: Iterable[TaskDefinition] | None = None) -> tuple[ScheduleEvaluation, ...]:
        """
        Evaluate scheduled definitions at a specific moment.

        Returns one ScheduleEvaluation for every supplied or registered
        definition.
        """

        moment = now if now is not None else django_timezone.now()

        if moment.tzinfo is None or moment.utcoffset() is None:
            raise ValueError(
                "ScheduleRunner requires a timezone-aware datetime."
            )

        source = (
            definitions
            if definitions is not None
            else self.registry.all()
        )

        results: list[ScheduleEvaluation] = []

        for definition in source:
            if not definition.enabled:
                results.append(
                    ScheduleEvaluation(
                        definition=definition,
                        due=False,
                        eligible=False,
                        reason="disabled",
                    )
                )
                continue

            local_moment = moment.astimezone(
                get_timezone(definition.timezone)
            )

            due = is_due(
                definition.expression,
                local_moment,
            )

            if not due:
                results.append(
                    ScheduleEvaluation(
                        definition=definition,
                        due=False,
                        eligible=False,
                        reason="not_due",
                    )
                )
                continue

            try:
                eligible = definition.should_run()

            except Exception as exc:
                raise ScheduleConditionError(
                    f"Condition evaluation failed for schedule "
                    f"{definition.key!r}."
                ) from exc

            results.append(
                ScheduleEvaluation(
                    definition=definition,
                    due=True,
                    eligible=eligible,
                    reason=(
                        "eligible"
                        if eligible
                        else "condition_not_met"
                    ),
                )
            )

        return tuple(results)

    def due(self, now: datetime | None = None) -> tuple[TaskDefinition, ...]:
        """Return definitions that are due and eligible."""

        return tuple(
            evaluation.definition
            for evaluation in self.evaluate(now)
            if evaluation.due and evaluation.eligible
        )

    def is_due(self, definition: TaskDefinition, now: datetime | None = None) -> bool:
        """Determine whether one definition is due and eligible."""

        evaluation = self.evaluate(
            now=now,
            definitions=(definition,),
        )

        return bool(
            evaluation
            and evaluation[0].due
            and evaluation[0].eligible
        )
