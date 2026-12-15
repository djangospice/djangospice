
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from django.db.models import QuerySet


class QuerySetScope(ABC):
    """
    Base class for reusable queryset scopes.

    A scope receives the current queryset, request, and ViewSet,
    and returns a restricted queryset.

    Scopes should not modify the original queryset in place.
    """

    @abstractmethod
    def apply(
        self,
        queryset: QuerySet,
        request: Any,
        view: Any,
    ) -> QuerySet:
        """
        Apply the scope and return the resulting queryset.
        """
        raise NotImplementedError
