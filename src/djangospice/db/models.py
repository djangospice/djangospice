from __future__ import annotations

import os
import re
import json
import semver
from slugify import slugify

from decimal import Decimal
from datetime import datetime, date, time
from model_utils.models import TimeStampedModel, UUIDModel
from django.db import models
from django.core.exceptions import ValidationError
from djangospice.core.datatypes import DataType
from djangospice.db.queryset import Manager, QuerySet
from djangospice.sequence.mixins import SequenceMixin
from .mixins import SerializesModels



class DirtyFields(models.Model):
    """
    A mixin to track changes (dirty fields) in a Django model and retrieve
    both old and new values for updated fields.
    """
    _original_state = None

    class Meta:
        abstract = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._store_original_state()

    def _store_original_state(self):
        """
        Stores the current state of the instance when it"s loaded or saved.
        """
        if self.pk:  # Only for saved instances
            self._original_state = self._get_current_state_from_db()

    def _get_current_state_from_db(self):
        """
        Retrieves the current state of the instance from the database.
        """
        return self.__class__.objects.filter(pk=self.pk).values(*[field.name for field in self._meta.fields]).first()

    # ------------------ Dirty Field Tracking ------------------

    def get_dirty_fields(self):
        """
        Returns a dictionary of fields that have changed, with their old and new values.
        """
        if not self._original_state:
            return {}

        dirty_fields = {}
        for field in self._meta.fields:
            if self._is_field_dirty(field):
                field_name = field.name
                dirty_fields[field_name] = {
                    "old": self._original_state.get(field_name),
                    "new": getattr(self, field_name),
                }
        return dirty_fields
    
    def get_old_value(self, field_name):
        """
        Returns the old value of a specific field if it"s dirty.
        """
        dirty_fields = self.get_dirty_fields()
        return dirty_fields.get(field_name, {}).get("old")

    def get_new_value(self, field_name):
        """
        Returns the new value of a specific field if it"s dirty.
        """
        dirty_fields = self.get_dirty_fields()
        return dirty_fields.get(field_name, {}).get("new")

    def _is_field_dirty(self, field):
        """
        Checks if a given field has been updated compared to the original state.
        """
        current_value = getattr(self, field.name)
        original_value = self._original_state.get(field.name) if self._original_state else None
        return current_value != original_value

    def is_dirty(self, field_name):
        """
        Checks if a specific field is dirty (updated).
        """
        return field_name in self.get_dirty_fields()

    def save(self, *args, **kwargs):
        """
        Saves the instance and updates the original state after saving.
        """
        super().save(*args, **kwargs)
        self._store_original_state()


class FileFields(models.Model):
    """
    A mixin that provides file deletion for image and file fields.
    """
    class Meta:
        abstract = True

    def _delete_file(self, file_field):
        """Delete the file associated with the given file field if it exists."""
        if file_field and os.path.isfile(file_field.path):
            try:
                os.remove(file_field.path)
            except:
                pass

    def _handle_file(self, old_instance):
        """Handle deletion of old files if they are updated or cleared."""
        for field in self._get_file_fields():
            old_file = getattr(old_instance, field)
            new_file = getattr(self, field)

            # Delete the old file if it"s being updated or cleared
            if old_file and (old_file != new_file or new_file is None):
                self._delete_file(old_file)

    def _get_file_fields(self):
        """Return a list of image and file fields in the model."""
        return [
            field.name for field in self._meta.fields 
            if isinstance(field, (models.ImageField, models.FileField))
        ]
    
    def save(self, *args, **kwargs):
        # If updating an existing profile, handle file deletions
        if self.pk:
            old_instance = self.__class__.objects.filter(pk=self.pk).first()
            if old_instance:
                self._handle_file(old_instance)

        # Proceed with the regular save process
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Delete associated files when the instance is deleted."""
        for field in self._get_file_fields():
            self._delete_file(getattr(self, field))

        # Call the parent class delete method
        super().delete(*args, **kwargs)


class Versionable(models.Model):
    version_number = models.CharField(max_length=20, help_text="Version number should be in the form 'X.Y.Z' (example: 1.0.0)")
    version_year = models.CharField(max_length=100, blank=True, null=True)
    effective_from = models.DateField(blank=True, null=True)
    effective_to = models.DateField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True  # Mark this as an abstract class

    @property
    def version_text(self):
        if not self.version_year:
            return f"{self.version_number}"
        return f"{self.version_year}.{self.version_number}"

    @classmethod
    def get_active(cls):
        return cls.objects.filter(is_active=True).first()

    @classmethod
    def get_latest(cls, exclude_pk=None, **kwargs):
        
        queryset = cls.objects.filter(**kwargs).exclude(version_number__isnull=True)
        
        if exclude_pk:
            queryset = queryset.exclude(pk=exclude_pk)

        all_versions = list(queryset)

        if not all_versions:
            return None

        try:
            # Sort using semver-aware comparison
            all_versions.sort(
                key=lambda obj: semver.VersionInfo.parse(obj.version_number),
                reverse=True
            )
            return all_versions[0]
        except ValueError as e:
            raise ValidationError(f"Invalid version format found in database: {e}")

    def clean(self):
        """
        Custom validation to ensure version follows the correct format.
        """
        if self.version_number:
            try:
                # Parse the version to check if it"s valid
                semver.VersionInfo.parse(self.version_number)
            except ValueError:
                raise ValidationError(f"Version {self.version_number} is not a valid semantic version. It should be in the form 'X.Y.Z' ")
    
    def activate(self):
        self.is_active = True
        self.save()

    def deactivate(self):
        self.is_active = False
        self.save()
    
    def get_previous(self, index=0):
        previous = self.__class__.objects.filter(created__lt=self.created).order_by("-created")
        try:
            if index < len(previous):
                return previous[index]
        except IndexError:
            pass
        return None
    
    def increment_version(self, bump_type="patch"):
        """
        Increment the version based on the bump_type.
        :param bump_type: str, one of ["major", "minor", "patch"]
        """
        kwargs = self.get_version_filter()
        try:
            latest_record = self.__class__.get_latest(exclude_pk=self.pk, **kwargs)
            if latest_record:
                current_version = semver.VersionInfo.parse(latest_record.version_number)
                if bump_type == "major":
                    self.version_number = current_version.bump_major()
                elif bump_type == "minor":
                    self.version_number = current_version.bump_minor()
                else:  # default to patch bump
                    self.version_number = current_version.bump_patch()
            else:
                self.version_number = "1.0.0"  # Start with the initial version if no previous version exists
        except Exception as e:
            raise ValidationError(f"Error incrementing version: {str(e)}")

    def get_version_filter(self):
        """
        Define the filter criteria for determining the latest version.
        Override this in subclasses to customize the filter criteria.
        """
        return {}

    def save(self, *args, **kwargs):
        # Allow manual version override, but still run validation
        if not self.version_number:
            self.increment_version(kwargs.pop("bump_type", "patch"))

        # Run the custom validation before saving
        self.full_clean()  # Calls the clean() method

        super().save(*args, **kwargs)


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


class ActiveRecord(models.Model):
    objects = Manager()

    class Meta:
        abstract = True

    @classmethod
    def query(cls) -> QuerySet:
        return cls.objects.all()

    @classmethod
    def all(cls):
        return cls.query()

    # Retrieval

    @classmethod
    def find(cls, pk):
        return cls.query().find(pk)

    @classmethod
    def find_or_fail(cls, pk):
        return cls.query().find_or_fail(pk)

    @classmethod
    def first(cls):
        return cls.query().first()

    @classmethod
    def first_or_fail(cls):
        return cls.query().first_or_fail()

    @classmethod
    def last(cls):
        return cls.query().last()

    @classmethod
    def latest(cls, *fields):
        return cls.query().latest(*fields)

    @classmethod
    def oldest(cls, *fields):
        return cls.query().oldest(*fields)

    # Conditions

    @classmethod
    def where(cls, *args, **kwargs):
        return cls.query().where(*args, **kwargs)

    @classmethod
    def or_where(cls, *args, **kwargs):
        return cls.query().or_where(*args, **kwargs)

    @classmethod
    def where_not(cls, *args, **kwargs):
        return cls.query().where_not(*args, **kwargs)

    @classmethod
    def where_any(cls, *conditions):
        return cls.query().where_any(*conditions)

    @classmethod
    def where_all(cls, *conditions):
        return cls.query().where_all(*conditions)

    @classmethod
    def where_in(cls, field, values):
        return cls.query().where_in(field, values)

    @classmethod
    def where_not_in(cls, field, values):
        return cls.query().where_not_in(field, values)

    @classmethod
    def where_between(cls, field, start, end):
        return cls.query().where_between(field, start, end)

    @classmethod
    def where_not_between(cls, field, start, end):
        return cls.query().where_not_between(field, start, end)

    @classmethod
    def where_null(cls, field):
        return cls.query().where_null(field)

    @classmethod
    def where_not_null(cls, field):
        return cls.query().where_not_null(field)

    # Conditional queries

    @classmethod
    def when(cls, condition, callback, default=None):
        return cls.query().when(condition, callback, default)

    @classmethod
    def unless(cls, condition, callback, default=None):
        return cls.query().unless(condition, callback, default)

    # Relationships

    @classmethod
    def where_has(cls, relation, condition=None):
        return cls.query().where_has(relation, condition)

    @classmethod
    def where_doesnt_have(cls, relation, condition=None):
        return cls.query().where_doesnt_have(relation, condition)

    @classmethod
    def with_related(cls, *relations):
        return cls.query().with_related(*relations)

    @classmethod
    def with_(cls, *relations):
        return cls.query().with_(*relations)

    # Subqueries

    @classmethod
    def where_exists(cls, queryset):
        return cls.query().where_exists(queryset)

    @classmethod
    def where_doesnt_exist(cls, queryset):
        return cls.query().where_doesnt_exist(queryset)

    # Ordering

    @classmethod
    def order_by(cls, *fields):
        return cls.query().order_by(*fields)

    @classmethod
    def order_by_asc(cls, *fields):
        return cls.query().order_by_asc(*fields)

    @classmethod
    def order_by_desc(cls, *fields):
        return cls.query().order_by_desc(*fields)

    @classmethod
    def in_random_order(cls):
        return cls.query().in_random_order()

    # Pagination

    @classmethod
    def paginate(cls, per_page=15):
        return cls.query().paginate(per_page)

    # Creation

    @classmethod
    def create(cls, **attributes):
        return cls.objects.create(**attributes)

    @classmethod
    def get_or_create(cls, defaults=None, **attributes):
        return cls.objects.get_or_create(
            defaults=defaults,
            **attributes,
        )

    @classmethod
    def update_or_create(cls, defaults=None, **attributes):
        return cls.objects.update_or_create(
            defaults=defaults,
            **attributes,
        )

    @classmethod
    def first_or_create(cls, defaults=None, **attributes):
        return cls.query().first_or_create(
            defaults=defaults,
            **attributes,
        )

    @classmethod
    def first_or_new(cls, defaults=None, **attributes):
        return cls.query().first_or_new(
            defaults=defaults,
            **attributes,
        )


class PermissionModel(models.Model, metaclass=PermissionMetaclass):
    class Meta:
        abstract = True


class BaseModel(SerializesModels, UUIDModel, TimeStampedModel, DirtyFields, FileFields, PermissionModel, ActiveRecord):

    class Meta:
        abstract = True
  

class Option(BaseModel, SequenceMixin):
    SEPARATOR = "_"
    name = models.CharField(max_length=255, unique=True)
    value = models.CharField(max_length=255, blank=True, null=True)
    slug = models.SlugField(max_length=255, blank=True, null=True)
    code = models.CharField(max_length=255, blank=True, null=True)
    description = models.CharField(max_length=255, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    is_visible = models.BooleanField(default=True)

    class Meta:
        abstract = True
        ordering = ["seq_number"]

    def __str__(self) -> str:
        if self.description:
            return self.description
        else:
            return self.value

    
    def __getattr__(self, name):
        option = self.get_option(name)
        return option
    
    def equals(self, option):
        if isinstance(option, Option):
            return self.pk == option.pk
        elif isinstance(option, str):
            if self.name.lower() == option.lower():
                return True
            
            try:
                option_instance = self.get_option(option)
                if isinstance(option_instance, Option):
                    return self.pk == option_instance.pk
                else:
                    # Handle the case where option_instance is not an Option
                    raise ValueError(f"The provided option '{option}' is not a valid Option instance.")
            except Exception as e:
                # Handle potential errors from get_option method
                raise ValueError(f"Error getting option instance: {e}")
        else:
            # If option is neither Option nor string
            raise TypeError(f"Expected Option or string, got {type(option).__name__} instead.")

    
    def save(self, *args, **kwargs):
        self.slug = slugify(self.name, separator=self.SEPARATOR)
        self.name = str(self.name).upper()
        if not self.value:
            # Convert NAME_CONSTANT to human-readable value
            self.value = self.name.replace("_", " ").title()
        super().save(*args, **kwargs)

    @classmethod
    def get_option(cls, name):
        # Attempt to find an object by name
        instance = cls.objects.filter(name=name).first()

        if instance:
            return instance

        # If not found, try to find by slug
        instance = cls.objects.filter(slug=name).first()

        if instance:
            return instance
        
        # If not found, try to find by code
        instance = cls.objects.filter(code=name).first()

        if instance:
            return instance

        # If still not found, generate slug and search again
        slug = slugify(name, separator=cls.SEPARATOR)
        instance = cls.objects.filter(slug=slug).first()

        if instance:
            return instance

        # If no instance is found, raise an AttributeError
        raise AttributeError(f"{cls.__name__} object has no option '{name}'")

    @classmethod
    def get_value(cls, name):
        option = cls.get_option(name)
        return option.value
    
    @classmethod
    def get_choices(cls):
        return cls.objects.all()
    
    @classmethod
    def get_active_choices(cls):
        return cls.objects.filter(is_visible=True)


class Model(BaseModel):

    class Meta:
        abstract = True
  

class Config(UUIDModel):
   
    name = models.CharField(max_length=255, unique=True, help_text="Configuration item name, must be unique")
    label = models.CharField(max_length=255, blank=True, null=True,help_text="Optional display label for this setting")
    value = models.CharField(max_length=255, blank=True, null=True, help_text="Current configuration value, modifiable by the user")
    type = models.CharField(max_length=50, choices=DataType.choices, help_text="Data type acceptable for this configuration item")
    default = models.CharField(max_length=255, blank=True, null=True, help_text="Default value if configuration value is empty or nullable")
    options = models.JSONField(default=dict, null=True, blank=True, help_text="Acceptable values for the configuration item (as a dictionary)")
    group = models.CharField(max_length=255, blank=True, null=True, help_text="Group name to organize related settings")

    class Meta:
        abstract = True

    @property
    def setting_value(self):
        return self.get_effective_value()

    def __str__(self):
        return f"{self.name} ({self.type})"
    
    def save(self, *args, **kwargs):
        # Set the label if it"s empty, using the name field as a basis
        if not self.label and self.name:
            # You can customize this label generation logic as needed
            self.label = re.sub(r"[_-]", " ", self.name).title()  # Replaces undersdjangospices/dashes with spaces and capitalizes the words   
        super().save(*args, **kwargs)

    def get_display_name(self):
        """Return the label if available, otherwise fall back to the name."""
        return self.label if self.label else self.name

    def parse_value(self, value, data_type):
        """Parse the value based on the data type."""
        if data_type == DataType.INTEGER:
            return int(value)
        if data_type == DataType.DECIMAL:
            return Decimal(value)
        elif data_type == DataType.BOOLEAN:
            return str(value).lower() in ["true", "1", "yes"]
        elif data_type in [DataType.LIST, DataType.JSON]:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return []
        elif data_type == DataType.DATE:
            return datetime.strptime(value, "%Y-%m-%d").date()
        elif data_type == DataType.DATETIME:
            return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        elif data_type == DataType.TIME:
            return datetime.strptime(value, "%H:%M:%S").time()
        return value

    def format_value(self, value, data_type):
        """Format the value to a string representation based on the data type."""
        if data_type in [DataType.DATE, DataType.DATETIME, DataType.TIME]:
            return value.isoformat() if isinstance(value, (date, datetime, time)) else str(value)
        return str(value)

    def get_effective_value(self):
        """Returns the current value or default if the value is not set."""
        return self.get_value() if self.value else self.get_default_value()

    def get_value(self):
        """Parse the value field based on its type."""
        if not self.value:
            return None
        return self.parse_value(self.value, self.type)

    def get_default_value(self):
        """Parse the default field based on its type."""
        if not self.default:
            return None
        return self.parse_value(self.default, self.type)

    def get_options(self):
        """Retrieve acceptable options as a dictionary."""
        return self.options or {}

    def has_options(self):
        """Check if the setting has predefined options."""
        return bool(self.options)

    def get_option_value(self, option):
        """Retrieve the value of a specific option key."""
        return self.get_options().get(option)

    def set_value(self, value):
        """Set the value and ensure its formatted correctly for storage."""
        self.value = self.format_value(value, self.type)
        self.save()

    def set_default_value(self, value):
        """Set the default value and ensure its formatted correctly for storage."""
        self.default = self.format_value(value, self.type)
        self.save()


