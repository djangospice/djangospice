from __future__ import annotations

import hashlib
import json
from typing import Any


def idempotency_hash(job_path: str, payload: dict[str, Any]) -> str:

    normalized = dict(payload)

    # These values change between dispatches and are not
    # part of the business operation's identity.
    for key in ("_id", "status", "current", "total"):
        normalized.pop(key, None)

    content = {
        "job_path": job_path,
        "payload": normalized,
    }

    encoded = json.dumps(
        content,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()