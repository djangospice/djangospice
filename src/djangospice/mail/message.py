import base64

from pathlib import Path
from typing import Any, Mapping, Optional, Sequence, Union
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from djangospice.core.serializable import Serializable


Recipient = Union[str, Sequence[str]]


class MailMessage(Serializable):
    """
    Fluent email message builder backed by Django's email framework.

    Example:

        Mail.to("john@example.com") \
            .subject("Welcome") \
            .template("emails/welcome.html", {"name": "John"}) \
            .send()

    Serialization:

        payload = message.to_dict()
        restored = MailMessage.from_dict(payload)
    """

    def __init__(self, recipients: Optional[Recipient] = None):
        self._to = self._resolve_recipients(recipients)
        self._cc = []
        self._bcc = []
        self._reply_to = []

        self._from_email = None
        self._subject = ""

        self._text_content = None
        self._html_content = None

        self._attachments = []
        self._headers = {}

    # ------------------------------------------------------------------
    # Recipients
    # ------------------------------------------------------------------
    
    @staticmethod
    def _resolve_recipients(recipients) -> list[str]:
        """
        Resolve and validate email recipients.
        """

        if recipients is None:
            return []

        if isinstance(recipients, str):
            recipients = [recipients]

        elif not isinstance(recipients, Sequence):
            recipients = [recipients]

        resolved = []

        for recipient in recipients:
            if isinstance(recipient, str):
                email = recipient.strip()

            elif hasattr(recipient, "email"):
                email = getattr(recipient, "email", None)

                if not isinstance(email, str):
                    raise ValueError(
                        "Recipient must have a valid email attribute."
                    )

                email = email.strip()

            else:
                raise ValueError(
                    "Recipients must be email strings or objects "
                    "with an email attribute."
                )

            try:
                validate_email(email)
            except ValidationError as exc:
                raise ValueError(
                    f"Invalid email address: {email}"
                ) from exc

            resolved.append(email)

        return resolved


    def to(self, recipients: Recipient):
        self._to.extend(self._resolve_recipients(recipients))
        return self

    def cc(self, recipients: Recipient):
        self._cc.extend(self._resolve_recipients(recipients))
        return self

    def bcc(self, recipients: Recipient):
        self._bcc.extend(self._resolve_recipients(recipients))
        return self

    def reply_to(self, recipients: Recipient):
        self._reply_to.extend(self._resolve_recipients(recipients))
        return self

    # ------------------------------------------------------------------
    # Sender
    # ------------------------------------------------------------------

    def from_(self, address: str, name: Optional[str] = None):
        self._from_email = (
            f"{name} <{address}>" if name else address
        )
        return self

    # ------------------------------------------------------------------
    # Message content
    # ------------------------------------------------------------------

    def subject(self, subject: str):
        self._subject = subject
        return self

    def text(self, content: str):
        self._text_content = content
        return self

    def html(self, content: str):
        self._html_content = content
        return self

    def template(self, template_name: str, context: Optional[Mapping[str, Any]] = None, *, using: Optional[str] = None):
        self._html_content = render_to_string(
            template_name,
            context=context or {},
            using=using,
        )
        return self

    def text_template(self, template_name: str, context: Optional[Mapping[str, Any]] = None, *, using: Optional[str] = None):
        self._text_content = render_to_string(
            template_name,
            context=context or {},
            using=using,
        )
        return self

    def subject_template(self, template_name: str, context: Optional[Mapping[str, Any]] = None, *, using: Optional[str] = None):
        self._subject = render_to_string(
            template_name,
            context=context or {},
            using=using,
        ).strip()

        return self

    # ------------------------------------------------------------------
    # Attachments
    # ------------------------------------------------------------------

    def attach(self, path_or_name: str, content: Optional[bytes] = None, mimetype: Optional[str] = None):
        """
        Attach a file or in-memory content.

        File:

            .attach("/reports/monthly.pdf")

        In-memory content:

            .attach("report.pdf", pdf_bytes, "application/pdf")
        """

        if content is not None:
            if isinstance(content, str):
                content = content.encode("utf-8")

            self._attachments.append({
                "type": "content",
                "filename": path_or_name,
                "content": content,
                "mimetype": mimetype,
            })

            return self

        path = Path(path_or_name)

        if not path.is_file():
            raise FileNotFoundError(
                f"Mail attachment does not exist: {path}"
            )

        self._attachments.append({
            "type": "path",
            "path": path,
        })

        return self

    def attach_file(self, path: str):
        return self.attach(path)

    def attach_data(self, content: bytes, filename: str, mimetype: Optional[str] = None):
        return self.attach(
            filename,
            content,
            mimetype,
        )

    # ------------------------------------------------------------------
    # Headers
    # ------------------------------------------------------------------

    def header(self, name: str, value: str):
        self._headers[name] = value
        return self

    def headers(self, headers: Mapping[str, str]):
        self._headers.update(headers)
        return self

    # ------------------------------------------------------------------
    # Django email construction
    # ------------------------------------------------------------------

    def _build_email(self, connection=None):
        from_email = (
            self._from_email
            or getattr(settings, "DEFAULT_FROM_EMAIL", None)
        )

        body = self._text_content or ""

        email = EmailMultiAlternatives(
            subject=self._subject,
            body=body,
            from_email=from_email,
            to=self._to,
            cc=self._cc,
            bcc=self._bcc,
            reply_to=self._reply_to,
            headers=self._headers,
            connection=connection,
        )

        if self._html_content is not None:
            email.attach_alternative(
                self._html_content,
                "text/html",
            )

        for attachment in self._attachments:
            attachment_type = attachment["type"]

            if attachment_type == "path":
                email.attach_file(
                    str(attachment["path"])
                )

            elif attachment_type == "content":
                email.attach(
                    attachment["filename"],
                    attachment["content"],
                    attachment.get("mimetype"),
                )

            elif attachment_type == "django_file":
                file = attachment["file"]

                email.attach(
                    attachment["filename"],
                    file.read(),
                    attachment.get("mimetype"),
                )

        return email

    # ------------------------------------------------------------------
    # Sending
    # ------------------------------------------------------------------

    def send(self, fail_silently: bool = False, connection=None):
        """
        Send using Django's configured email backend.

        A connection can be supplied to reuse an existing
        Django email connection.
        """

        email = self._build_email(connection=connection)

        return email.send(fail_silently=fail_silently)

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """
        Serialize the message into a queue-safe dictionary.

        File paths are retained as paths.
        In-memory attachments are base64 encoded.

        Live Django File objects and email connections are
        deliberately not serialized.
        """

        attachments = []

        for attachment in self._attachments:
            attachment_type = attachment["type"]

            if attachment_type == "path":
                attachments.append({
                    "type": "path",
                    "path": str(attachment["path"]),
                })

            elif attachment_type == "content":
                content = attachment["content"]

                attachments.append({
                    "type": "content",
                    "filename": attachment["filename"],
                    "content": base64.b64encode(
                        content
                    ).decode("ascii"),
                    "mimetype": attachment.get("mimetype"),
                })

            elif attachment_type == "django_file":
                raise TypeError(
                    "Django File attachments must be converted "
                    "to stored files or in-memory content before "
                    "queueing."
                )

        return {
            "to": list(self._to),
            "cc": list(self._cc),
            "bcc": list(self._bcc),
            "reply_to": list(self._reply_to),
            "from_email": self._from_email,
            "subject": self._subject,
            "text_content": self._text_content,
            "html_content": self._html_content,
            "headers": dict(self._headers),
            "attachments": attachments,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MailMessage":
        """
        Restore a MailMessage from its serialized representation.
        """

        message = cls(
            recipients=data.get("to", [])
        )

        message._cc = list(data.get("cc", []))
        message._bcc = list(data.get("bcc", []))
        message._reply_to = list(data.get("reply_to", []))

        message._from_email = data.get("from_email")
        message._subject = data.get("subject", "")

        message._text_content = data.get("text_content")
        message._html_content = data.get("html_content")

        message._headers = dict(data.get("headers", {}))

        for attachment in data.get("attachments", []):
            attachment_type = attachment.get("type")

            if attachment_type == "path":
                message._attachments.append({
                    "type": "path",
                    "path": Path(attachment["path"]),
                })

            elif attachment_type == "content":
                message._attachments.append({
                    "type": "content",
                    "filename": attachment["filename"],
                    "content": base64.b64decode(
                        attachment["content"],
                        validate=True,
                    ),
                    "mimetype": attachment.get("mimetype"),
                })

            else:
                raise ValueError(
                    f"Unsupported serialized attachment type: "
                    f"{attachment_type}"
                )

        return message




