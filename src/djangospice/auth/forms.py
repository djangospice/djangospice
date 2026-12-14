
from django.conf import settings

from captcha_kit.fields import CaptchaField

from allauth.account.forms import (
    PasswordField,
    LoginForm as AllauthLoginForm,
    ReauthenticateForm as AllauthReauthenticateForm,
    ResetPasswordForm as AllauthResetPasswordForm,
    SignupForm as AllauthSignupForm,
)
from allauth.socialaccount.forms import (
    SignupForm as AllauthSocialSignupForm,
)
from allauth.account.forms import (
    RequestLoginCodeForm as AllauthRequestLoginCodeForm,
)

from allauth.utils import set_form_field_order


def is_captcha_enabled():
    return getattr(settings, "CAPTCHA_ENABLED", False)


class CaptchaMixin:
    """
    Adds CAPTCHA validation when CAPTCHA is enabled.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if is_captcha_enabled():
            self.fields["captcha"] = CaptchaField()


class SignupForm(CaptchaMixin, AllauthSignupForm):
    """
    Form rendered during user registration.
    """

    field_order = [
        "email",
        "password1",
        "password2",
        "captcha",
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["password1"] = PasswordField(
            label="Password",
            autocomplete="new-password",
        )

        self.fields["password2"] = PasswordField(
            label="Password (again)",
            autocomplete="new-password",
        )

        set_form_field_order(self, self.field_order)


class SocialSignupForm(CaptchaMixin, AllauthSocialSignupForm):
    """
    Form rendered when a user registers through a social account.
    """
    pass


class LoginForm(CaptchaMixin, AllauthLoginForm):
    """
    Custom login form.
    """
    pass


class ResetPasswordForm(CaptchaMixin, AllauthResetPasswordForm):
    """
    Custom password-reset form.
    """
    pass


class RequestLoginCodeForm(CaptchaMixin, AllauthRequestLoginCodeForm):
    """
    Form used to request a passwordless login code.
    """
    pass


class ReauthenticateForm(AllauthReauthenticateForm):
    """
    Custom reauthentication form.

    CAPTCHA is intentionally excluded because this is an
    authenticated security workflow.
    """
    pass


