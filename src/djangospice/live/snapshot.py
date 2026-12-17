
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from django.core import signing
from django.core.exceptions import PermissionDenied
from django.utils.crypto import constant_time_compare

from djangospice.exec.identity import ClassIdentity

from .exceptions import (
    ExpiredSnapshot,
    InvalidSnapshot,
    SnapshotError,
    SnapshotIdentityMismatch,
)
from .component import LiveComponent


SNAPSHOT_SALT = "djangospice.live.snapshot"
SNAPSHOT_VERSION = 1


@dataclass(frozen=True)
class Snapshot:
    """
    Verified Live component snapshot.

    Contains serialized component state, component metadata,
    and identity information. It does not contain executable
    Python objects.
    """

    identity: str
    state: dict[str, Any]
    owner: str
    metadata: dict[str, Any]
    version: int = SNAPSHOT_VERSION

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> Snapshot:
        if not isinstance(payload, Mapping):
            raise InvalidSnapshot(
                "Snapshot payload must be a mapping."
            )

        required = {
            "identity",
            "state",
            "owner",
            "version",
        }

        if not required.issubset(payload):
            raise InvalidSnapshot(
                "Snapshot payload is incomplete."
            )

        identity = payload["identity"]
        state = payload["state"]
        owner = payload["owner"]
        metadata = payload.get("metadata", {})
        version = payload["version"]

        if not isinstance(identity, str) or not identity:
            raise InvalidSnapshot("Invalid component identity.")

        if not isinstance(state, dict):
            raise InvalidSnapshot("Invalid component state.")

        if not isinstance(owner, str):
            raise InvalidSnapshot("Invalid snapshot owner.")

        if not isinstance(metadata, dict):
            raise InvalidSnapshot("Invalid component metadata.")

        if version != SNAPSHOT_VERSION:
            raise InvalidSnapshot(
                "Unsupported snapshot version."
            )

        return cls(
            identity=identity,
            state=state,
            owner=owner,
            metadata=metadata,
            version=version,
        )


class SnapshotManager:
    """
    Creates, signs, verifies, and restores Live component snapshots.
    """

    salt = SNAPSHOT_SALT

    @classmethod
    def get_identity(cls, component: LiveComponent) -> str:
        return str(ClassIdentity.from_class(type(component)))

    @classmethod
    def get_owner(cls, request: Any) -> str:
        user = getattr(request, "user", None)

        if user is not None and user.is_authenticated:
            return f"user:{user.pk}"

        session = getattr(request, "session", None)

        if session is None:
            raise SnapshotError(
                "A session is required for anonymous Live snapshots."
            )

        if not session.session_key:
            session.save()

        return f"session:{session.session_key}"

    @classmethod
    def create(cls, component: LiveComponent, request: Any) -> str:
        payload = {
            "identity": cls.get_identity(component),
            "owner": cls.get_owner(request),
            "state": component.dehydrate(),
            "metadata": component.dehydrate_metadata(),
            "version": SNAPSHOT_VERSION,
        }

        return signing.dumps(
            payload,
            salt=cls.salt,
            compress=True,
        )

    @classmethod
    def decode(cls, token: str, *, max_age: int = 3600 ) -> Snapshot:
        if not isinstance(token, str) or not token:
            raise InvalidSnapshot("Snapshot token is missing.")

        try:
            payload = signing.loads(
                token,
                salt=cls.salt,
                max_age=max_age,
            )

        except signing.SignatureExpired as exc:
            raise ExpiredSnapshot(
                "The component snapshot has expired."
            ) from exc

        except signing.BadSignature as exc:
            raise InvalidSnapshot(
                "The component snapshot signature is invalid."
            ) from exc

        return Snapshot.from_payload(payload)

    @classmethod
    def verify(cls, component: LiveComponent, request: Any, token: str) -> Snapshot:
        snapshot = cls.decode(
            token,
            max_age=component.snapshot_max_age,
        )

        expected_identity = cls.get_identity(component)

        if not constant_time_compare(
            snapshot.identity,
            expected_identity,
        ):
            raise SnapshotIdentityMismatch(
                "Snapshot belongs to another component."
            )

        expected_owner = cls.get_owner(request)

        if not constant_time_compare(
            snapshot.owner,
            expected_owner,
        ):
            raise PermissionDenied(
                "This component snapshot belongs to another session or user."
            )

        return snapshot

    @classmethod
    def restore(cls, component: LiveComponent, request: Any, token: str) -> Snapshot:
        snapshot = cls.verify(
            component,
            request,
            token,
        )

        try:
            component.hydrate(snapshot.state)
            component.hydrate_metadata(snapshot.metadata)

        except (TypeError, ValueError, AttributeError) as exc:
            raise InvalidSnapshot(
                "The component snapshot contains invalid state or metadata."
            ) from exc

        return snapshot

    @classmethod
    def refresh(cls, component: LiveComponent, request: Any) -> str:
        return cls.create(component, request)
