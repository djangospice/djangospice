from rest_framework import viewsets
from .paginators import Pagination
from .scoping import ScopedQuerySetMixin

class OptionModelViewSet(viewsets.ModelViewSet):
    """
    Generic ViewSet for OptionModels
    """
    pagination_class = Pagination
    search_fields = ["name"]
    ordering_fields = ["name", "id"]
    ordering = ["name"]


class BaseModelViewSet(ScopedQuerySetMixin, viewsets.ModelViewSet):
    pagination_class = Pagination
