from typing import Iterable
from django.contrib.auth.models import Permission as DjangoPermission
from django.db import transaction

from django.contrib.contenttypes.models import ContentType

from djangospice.package import Permission


class PermissionSync:

    CONTENT_TYPE_MODEL = "djangospice_app"

    @transaction.atomic
    def sync(self, app_label: str, declarations: Iterable[Permission]) -> list[DjangoPermission]:

        declarations = list(declarations)

        desired = {
            declaration.codename: declaration
            for declaration in declarations
        }

        if len(desired) != len(declarations):
            raise ValueError("Duplicate permission codenames are not allowed.")


        content_type, _ = ContentType.objects.get_or_create(
            app_label=app_label,
            model=self.CONTENT_TYPE_MODEL,
        )

        permissions = []

        for declaration in desired.values():
            permission, _ = DjangoPermission.objects.update_or_create(
                content_type=content_type,
                codename=declaration.codename,
                defaults={
                    "name": declaration.name,
                },
            )

            permissions.append(permission)

        DjangoPermission.objects.filter(
            content_type=content_type,
        ).exclude(
            codename__in=desired,
        ).delete()

        return permissions

    @transaction.atomic
    def remove(self, app_label: str) -> None:

        ContentType.objects.filter(
            app_label=app_label,
            model=self.CONTENT_TYPE_MODEL,
        ).delete()


permission_sync = PermissionSync()