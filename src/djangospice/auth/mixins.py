from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.urls import reverse


class RoleLoginRequiredMixin(LoginRequiredMixin):
    """
    Generic mixin for enforcing authentication and user permissions.

    Define allowed_roles in subclasses, for example:
    allowed_roles = ("is_staff",)
    """

    allowed_roles = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        if self.allowed_roles:
            if not any(
                getattr(request.user, role, False)
                for role in self.allowed_roles
            ):
                return self.handle_no_permission()

        return super().dispatch(request, *args, **kwargs)

    def get_user(self):
        return self.request.user


class StaffLoginRequired(RoleLoginRequiredMixin):
    allowed_roles = ("is_staff",)


class RedirectAuthenticated:

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(reverse("account_redirect"))

        return super().dispatch(request, *args, **kwargs)


