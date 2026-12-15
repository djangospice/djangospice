from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status


class BulkDeleteMixin:
    @action(detail=False, methods=["post"], url_path="bulk-delete")
    def bulk_delete(self, request, *args, **kwargs):
        """
        Delete multiple objects by IDs.
        Example payload: { "ids": [1, 2, 3] }
        """
        ids = request.data.get("ids", [])
        if not isinstance(ids, list) or not ids:
            return Response({"detail": "Invalid or empty ids list."},
                            status=status.HTTP_400_BAD_REQUEST)

        queryset = self.get_queryset().filter(id__in=ids)
        deleted_count = queryset.count()
        queryset.delete()

        return Response({"deleted": deleted_count}, status=status.HTTP_200_OK)
