from django.conf import settings

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from djangospice.mail import Mail


class SocialAccountAdapter(DefaultSocialAccountAdapter):

    def is_open_for_signup(self, request, sociallogin):
        return getattr(
            settings,
            "ACCOUNT_ALLOW_REGISTRATION",
            True,
        )


class UserAccountAdapter(DefaultAccountAdapter):
    """Common account behavior for the project."""

    def is_open_for_signup(self, request):
        return getattr(
            settings,
            "ACCOUNT_ALLOW_REGISTRATION",
            True,
        )

    def send_mail(self, template_prefix, email, context):
        subject = f"{template_prefix}_subject.txt"
        message = f"{template_prefix}_message.txt"

        return (
            Mail.to(email)
            .subject_template(subject, context)
            .text_template(message, context)
            .queue()
        )

    def send_confirmation_mail(self, request, emailconfirmation, signup):
        user = emailconfirmation.email_address.user

        # Social account registration handles its own confirmation flow.
        if user.socialaccount_set.exists():
            return

        return super().send_confirmation_mail(
            request,
            emailconfirmation,
            signup,
        )

