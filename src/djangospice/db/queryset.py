
from functools import reduce
from operator import and_, or_

from django.core.exceptions import FieldDoesNotExist
from django.core.paginator import Paginator
from django.db import models
from django.db.models import Exists, OuterRef, Q


class QuerySet(models.QuerySet):
    """
    Fluent query interface for Djangospice models.

    Provides a fluent API while retaining Django ORM
    behaviour, lookups, QuerySets and database operations.
    """

    # ------------------------------------------------------------------
    # Basic queries
    # ------------------------------------------------------------------

    def where(self, *args, **kwargs):
        """
        Filter records using Django lookups or fluent conditions.

        Examples:
            User.objects.where(active=True)
            User.objects.where("age", 18)
            User.objects.where("age", ">=", 18)
            User.objects.where(Q(active=True))
        """
        if not args:
            return self.filter(**kwargs)

        return self.filter(
            self._resolve_condition(*args),
            **kwargs,
        )

    def or_where(self, *args, **kwargs):
        """
        Add a condition group that can contain OR expressions.

        Existing QuerySet filters remain combined using AND.

        Example:
            User.objects.where(active=True).or_where(
                Q(role="admin") | Q(role="manager")
            )

        For a direct OR between multiple conditions, use where_any().
        """
        if not args and not kwargs:
            raise TypeError("or_where() requires a condition.")

        condition = self._resolve_condition(*args) if args else Q()

        if kwargs:
            condition &= Q(**kwargs)

        return self.filter(condition)

    def where_not(self, *args, **kwargs):
        """
        Exclude records matching the supplied conditions.
        """
        if not args:
            return self.exclude(**kwargs)

        condition = self._resolve_condition(*args)

        if kwargs:
            condition &= Q(**kwargs)

        return self.exclude(condition)

    def find(self, pk):
        """Return a record by primary key, or None."""
        return self.filter(pk=pk).first()

    def find_or_fail(self, pk):
        """Return a record by primary key or raise DoesNotExist."""
        return self.get(pk=pk)

    def first_or_fail(self):
        """Return the first record or raise DoesNotExist."""
        instance = self.first()

        if instance is None:
            raise self.model.DoesNotExist(
                f"No {self.model.__name__} record was found."
            )

        return instance

    def latest(self, *fields):
        """Return the latest record using Django's latest() semantics."""
        return super().latest(*fields)

    def oldest(self, *fields):
        """Return the earliest record using Django's earliest() semantics."""
        return super().earliest(*fields)

    # ------------------------------------------------------------------
    # Conditional queries
    # ------------------------------------------------------------------

    def when(self, condition, callback, default=None):
        """
        Apply a query modification when condition is truthy.

        Callbacks receive (queryset, condition).

        Example:
            User.objects.when(
                role,
                lambda query, value: query.where(role=value),
            )
        """
        if condition:
            return callback(self, condition)

        if default is not None:
            return default(self, condition)

        return self

    def unless(self, condition, callback, default=None):
        """
        Apply a query modification when condition is falsy.

        Callbacks receive (queryset, condition).
        """
        if not condition:
            return callback(self, condition)

        if default is not None:
            return default(self, condition)

        return self

    # ------------------------------------------------------------------
    # Grouped conditions
    # ------------------------------------------------------------------

    @staticmethod
    def _as_q(condition):
        """Convert a dictionary or Q object into a Q object."""
        if isinstance(condition, Q):
            return condition

        if isinstance(condition, dict):
            return Q(**condition)

        raise TypeError(
            "Conditions must be Django Q objects or dictionaries."
        )

    def _combine_conditions(self, conditions, operator):
        if not conditions:
            raise ValueError("At least one condition is required.")

        queries = [
            self._as_q(condition)
            for condition in conditions
        ]

        return self.filter(reduce(operator, queries))

    def where_any(self, *conditions):
        """
        Match records satisfying at least one condition.

        Example:
            User.objects.where_any(
                {"role": "admin"},
                {"role": "manager"},
                Q(is_superuser=True),
            )
        """
        return self._combine_conditions(conditions, or_)

    def where_all(self, *conditions):
        """
        Match records satisfying all supplied conditions.

        Example:
            User.objects.where_all(
                {"active": True},
                Q(age__gte=18),
            )
        """
        return self._combine_conditions(conditions, and_)

    # ------------------------------------------------------------------
    # Condition resolution
    # ------------------------------------------------------------------

    def _resolve_condition(self, *args):
        """
        Convert fluent where arguments into Django Q objects.

        Supported:
            where(Q(...))
            where("age", 18)
            where("age__gte", 18)
            where("age", ">=", 18)
            where("name", "!=", "Brian")
        """
        if len(args) == 1:
            if isinstance(args[0], Q):
                return args[0]

            raise TypeError(
                "where() requires a lookup and value, "
                "or a Django Q object."
            )

        if len(args) == 2:
            lookup, value = args

            if not isinstance(lookup, str) or not lookup:
                raise TypeError(
                    "Lookup must be a non-empty string."
                )

            return Q(**{lookup: value})

        if len(args) == 3:
            field, operator, value = args

            if not isinstance(field, str) or not field:
                raise TypeError(
                    "Field must be a non-empty string."
                )

            if not isinstance(operator, str):
                raise TypeError("Operator must be a string.")

            operator = operator.lower()

            operators = {
                "=": "exact",
                "!=": "exact",
                ">": "gt",
                ">=": "gte",
                "<": "lt",
                "<=": "lte",
                "like": "contains",
                "ilike": "icontains",
                "in": "in",
            }

            lookup_type = operators.get(operator)

            if lookup_type is None:
                raise ValueError(
                    f"Unsupported query operator: {operator}"
                )

            condition = Q(**{
                f"{field}__{lookup_type}": value
            })

            return ~condition if operator == "!=" else condition

        raise TypeError("Invalid where() arguments.")

    # ------------------------------------------------------------------
    # Field queries
    # ------------------------------------------------------------------

    def where_in(self, field, values):
        return self.filter(**{f"{field}__in": values})

    def where_not_in(self, field, values):
        return self.exclude(**{f"{field}__in": values})

    def where_between(self, field, start, end):
        return self.filter(
            **{f"{field}__range": (start, end)}
        )

    def where_not_between(self, field, start, end):
        return self.exclude(
            **{f"{field}__range": (start, end)}
        )

    def where_null(self, field):
        return self.filter(**{f"{field}__isnull": True})

    def where_not_null(self, field):
        return self.filter(**{f"{field}__isnull": False})

    def where_equal(self, field, value):
        return self.filter(**{field: value})

    def where_not_equal(self, field, value):
        return self.exclude(**{field: value})

    def where_greater_than(self, field, value):
        return self.filter(**{f"{field}__gt": value})

    def where_greater_than_or_equal(self, field, value):
        return self.filter(**{f"{field}__gte": value})

    def where_less_than(self, field, value):
        return self.filter(**{f"{field}__lt": value})

    def where_less_than_or_equal(self, field, value):
        return self.filter(**{f"{field}__lte": value})

    # ------------------------------------------------------------------
    # String queries
    # ------------------------------------------------------------------

    def where_like(self, field, value):
        """Case-insensitive partial matching."""
        return self.filter(**{f"{field}__icontains": value})

    def where_not_like(self, field, value):
        return self.exclude(**{f"{field}__icontains": value})

    def where_contains(self, field, value):
        return self.filter(**{f"{field}__contains": value})

    def where_starts_with(self, field, value):
        return self.filter(**{f"{field}__startswith": value})

    def where_ends_with(self, field, value):
        return self.filter(**{f"{field}__endswith": value})

    def where_iexact(self, field, value):
        return self.filter(**{f"{field}__iexact": value})

    def where_regex(self, field, pattern):
        return self.filter(**{f"{field}__regex": pattern})

    def where_iregex(self, field, pattern):
        return self.filter(**{f"{field}__iregex": pattern})

    # ------------------------------------------------------------------
    # Date and time queries
    # ------------------------------------------------------------------

    def where_date(self, field, value):
        return self.filter(**{f"{field}__date": value})

    def where_date_between(self, field, start, end):
        return self.filter(
            **{f"{field}__date__range": (start, end)}
        )

    def where_year(self, field, year):
        return self.filter(**{f"{field}__year": year})

    def where_month(self, field, month):
        return self.filter(**{f"{field}__month": month})

    def where_day(self, field, day):
        return self.filter(**{f"{field}__day": day})

    def where_week(self, field, week):
        return self.filter(**{f"{field}__week": week})

    def where_week_day(self, field, week_day):
        """
        Django weekday numbering:
        Sunday=1, Monday=2, ..., Saturday=7.
        """
        return self.filter(
            **{f"{field}__week_day": week_day}
        )

    def where_iso_week_day(self, field, week_day):
        """
        ISO weekday numbering:
        Monday=1, ..., Sunday=7.
        """
        return self.filter(
            **{f"{field}__iso_week_day": week_day}
        )

    def where_quarter(self, field, quarter):
        return self.filter(**{f"{field}__quarter": quarter})

    def where_time(self, field, value):
        return self.filter(**{f"{field}__time": value})

    def where_time_between(self, field, start, end):
        return self.filter(
            **{f"{field}__time__range": (start, end)}
        )

    # ------------------------------------------------------------------
    # Relationship queries
    # ------------------------------------------------------------------

    def _related_condition(self, relation, condition):
        """
        Resolve relationship conditions.

        Dictionary keys are automatically prefixed with the relation.
        Q objects should contain explicit Django relationship lookups.
        """
        if isinstance(condition, dict):
            condition = {
                key if key.startswith(f"{relation}__")
                else f"{relation}__{key}": value
                for key, value in condition.items()
            }

            return Q(**condition)

        if isinstance(condition, Q):
            return condition

        raise TypeError(
            "Relationship conditions must be dictionaries or Q objects."
        )

    def _relationship_exists(self, relation, condition=None):
        """
        Build a correlated subquery checking for matching related rows.
        """
        queryset = self.model._base_manager.using(self.db).filter(
            pk=OuterRef("pk"),
            **{f"{relation}__isnull": False},
        )

        if condition is not None:
            condition = self._related_condition(
                relation,
                condition,
            )
            queryset = queryset.filter(condition)

        return queryset

    def where_has(self, relation, condition=None):
        """
        Filter records that have matching related objects.

        Examples:
            User.objects.where_has("posts")

            User.objects.where_has(
                "posts",
                {"published": True},
            )

            User.objects.where_has(
                "posts",
                Q(posts__published=True),
            )
        """
        queryset = self._relationship_exists(
            relation,
            condition,
        )

        return self.filter(Exists(queryset))

    def where_doesnt_have(self, relation, condition=None):
        """
        Filter records without matching related objects.

        Examples:
            User.objects.where_doesnt_have("posts")

            User.objects.where_doesnt_have(
                "posts",
                {"published": True},
            )
        """
        queryset = self._relationship_exists(
            relation,
            condition,
        )

        return self.filter(~Exists(queryset))

    # ------------------------------------------------------------------
    # Subquery existence
    # ------------------------------------------------------------------

    def where_exists(self, queryset):
        """
        Filter records for which a subquery returns at least one row.

        The supplied queryset should contain an OuterRef() correlation.
        """
        return self.filter(Exists(queryset))

    def where_doesnt_exist(self, queryset):
        """Filter records for which a subquery returns no rows."""
        return self.filter(~Exists(queryset))

    def where_not_exists(self, queryset):
        return self.where_doesnt_exist(queryset)

    # ------------------------------------------------------------------
    # Eager loading
    # ------------------------------------------------------------------

    def with_related(self, *relations):
        """
        Eager-load relationships using Django's ORM.

        Uses select_related() for single-valued relationships and
        prefetch_related() for multi-valued relationships.

        Supports nested relationship paths.

        Examples:
            User.objects.with_related("profile", "posts")

            User.objects.with_related(
                "profile__organisation",
                "posts__comments",
            )
        """
        if not relations:
            return self

        select_relations = []
        prefetch_relations = []

        for relation in relations:
            if not isinstance(relation, str) or not relation:
                raise TypeError(
                    "Relationship paths must be non-empty strings."
                )

            current_model = self.model
            requires_prefetch = False

            for part in relation.split("__"):
                try:
                    field = current_model._meta.get_field(part)
                except FieldDoesNotExist as exc:
                    raise ValueError(
                        f"Invalid relationship path '{relation}' "
                        f"on {current_model.__name__}."
                    ) from exc

                if (
                    not field.is_relation
                    or field.related_model is None
                ):
                    raise ValueError(
                        f"'{part}' in '{relation}' is not a supported "
                        "model relationship."
                    )

                if field.many_to_many or field.one_to_many:
                    requires_prefetch = True

                current_model = field.related_model

            if requires_prefetch:
                prefetch_relations.append(relation)
            else:
                select_relations.append(relation)

        queryset = self

        if select_relations:
            queryset = queryset.select_related(*select_relations)

        if prefetch_relations:
            queryset = queryset.prefetch_related(*prefetch_relations)

        return queryset

    def with_(self, *relations):
        """Alias for with_related()."""
        return self.with_related(*relations)

    # ------------------------------------------------------------------
    # Creation and retrieval
    # ------------------------------------------------------------------

    def first_or_create(self, defaults=None, **kwargs):
        """
        Return the matching record or create it.

        Uses Django's get_or_create() implementation.
        """
        instance, _ = self.get_or_create(
            defaults=defaults,
            **kwargs,
        )

        return instance

    def first_or_new(self, defaults=None, **kwargs):
        """
        Return the first matching record or an unsaved instance.
        """
        instance = self.filter(**kwargs).first()

        if instance is not None:
            return instance

        attributes = {
            **(defaults or {}),
            **kwargs,
        }

        return self.model(**attributes)

    # ------------------------------------------------------------------
    # Ordering
    # ------------------------------------------------------------------

    def order_by_asc(self, *fields):
        return self.order_by(*fields)

    def order_by_desc(self, *fields):
        return self.order_by(
            *[f"-{field.lstrip('-')}" for field in fields]
        )

    def in_random_order(self):
        return self.order_by("?")

    def without_ordering(self):
        """Remove existing ordering."""
        return self.order_by()

    # ------------------------------------------------------------------
    # QuerySet composition
    # ------------------------------------------------------------------

    def none_if(self, condition):
        """Return an empty QuerySet when condition is truthy."""
        return self.none() if condition else self

    def filter_if(self, condition, *args, **kwargs):
        """Apply filters only when condition is truthy."""
        if condition:
            return self.filter(*args, **kwargs)

        return self

    def exclude_if(self, condition, *args, **kwargs):
        """Apply exclusions only when condition is truthy."""
        if condition:
            return self.exclude(*args, **kwargs)

        return self

    def distinct_by(self, *fields):
        """
        Return distinct records, optionally using distinct fields.

        Field-specific distinct behaviour depends on database support.
        """
        return self.distinct(*fields)

    # ------------------------------------------------------------------
    # Pagination
    # ------------------------------------------------------------------

    def paginate(self, per_page=15):
        """Return a Django Paginator for this QuerySet."""
        if (
            not isinstance(per_page, int)
            or isinstance(per_page, bool)
            or per_page < 1
        ):
            raise ValueError(
                "per_page must be a positive integer."
            )

        return Paginator(self, per_page)


class Manager(models.Manager.from_queryset(QuerySet)):
    """
    Manager providing Djangospice Active Record queries.

    All public ActiveRecordQuerySet methods are automatically
    exposed through this manager.
    """
    pass
