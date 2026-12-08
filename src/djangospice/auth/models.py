import uuid

from typing import ClassVar
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _
from djangospice.notification import Notifiable

from .managers import AuthenticatableManager


class Authenticatable(AbstractUser, Notifiable):
    id = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=True, unique=True)
    email = models.EmailField(_("email address"), unique=True)
    username = models.CharField(_("username"), max_length=100, blank=True, null=True)
    is_first_login = models.BooleanField(default=True)
   
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects: ClassVar[AuthenticatableManager] = AuthenticatableManager()


    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        abstract = True
        

    def __str__(self) -> str:
        return self.get_full_name()
    
