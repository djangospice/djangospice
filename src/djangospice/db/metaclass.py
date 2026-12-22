from django.db import models


class PermissionMetaclass(models.base.ModelBase):
    DEFAULT_ACTIONS = ["view", "add", "change", "delete"]

    def __new__(cls, name, bases, attrs):
        meta = attrs.get("Meta", None)

        # Collect permissions safely
        generated_permissions = []

        # -------------------------------------------------
        # 1 Only add custom permissions (NOT CRUD)
        # -------------------------------------------------
        perms_class = attrs.get("Permissions", None)

        if perms_class:
            for attr_name, value in perms_class.__dict__.items():
                if not attr_name.startswith("_"):
                    codename = f"{value}_{name.lower()}"
                    label = f"Can {value} {name.lower()}s"
                    generated_permissions.append((codename, label))

        # -------------------------------------------------
        # 2 Inject into Meta without overriding existing
        # -------------------------------------------------
        if generated_permissions:
            if meta:
                existing = getattr(meta, "permissions", [])
                meta.permissions = list(existing) + generated_permissions
            else:
                class Meta:
                    permissions = generated_permissions
                attrs["Meta"] = Meta

        return super().__new__(cls, name, bases, attrs)

