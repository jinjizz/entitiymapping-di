"""Do it once, however often it is asked: the ``Idempotency-Key`` header.

A browser on a bad connection, a proxy or an orchestrator repeats a request when the answer got lost. With a key, the
repeat gets the first answer instead of a second enquiry, property or run. Kept in Postgres, not in the cache, because
forgetting a key means doing the work twice. Answers are stored encrypted: some hold personal data.
"""

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, insert, update
from sqlalchemy.exc import IntegrityError

from propdocs_core.crypto import decrypt_secret, encrypt_secret
from propdocs_core.db import session_scope
from propdocs_core.models import IdempotencyKey

KEEP = timedelta(hours=24)
RUNNING = timedelta(seconds=60)  # a first attempt silent for this long has died; the repeat may take over
MAX_KEY_CHARS = 200


class KeyReusedError(ValueError):
    """The same key came with a different request."""


class StillRunningError(RuntimeError):
    """The first request with this key has not finished yet."""


def _hash(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _claim(key: str, request_hash: str) -> dict | None:
    """The stored answer, or None when this caller is to do the work."""
    now = datetime.now(UTC)
    with session_scope() as session:
        session.execute(delete(IdempotencyKey).where(IdempotencyKey.key == key, IdempotencyKey.expires_at < now))
    try:
        with session_scope() as session:
            session.execute(insert(IdempotencyKey).values(key=key, request_hash=request_hash,
                                                          expires_at=now + RUNNING))
        return None
    except IntegrityError:
        pass
    with session_scope() as session:
        row = session.get(IdempotencyKey, key)
        if row is None:  # the first attempt failed a moment ago and gave the key back
            raise StillRunningError
        if row.request_hash != request_hash:
            raise KeyReusedError
        if row.response_encrypted is None:
            raise StillRunningError
        return json.loads(decrypt_secret(row.response_encrypted))


def first_time(kind: str, name: str) -> bool:
    """True once per name in ``KEEP``: for things that must never be accepted twice, such as a sign-in answer."""
    try:
        with session_scope() as session:
            session.execute(insert(IdempotencyKey).values(key=_hash(kind, name), request_hash="",
                                                          expires_at=datetime.now(UTC) + KEEP))
        return True
    except IntegrityError:
        return False


def once(key: str | None, scope: str, request: dict, work: Callable[[], dict]) -> tuple[dict, bool]:
    """Run ``work`` unless this key has been answered. Returns the answer and whether it is a repeat.

    Args:
        key: The caller's Idempotency-Key. None or empty does the work with no memory of it.
        scope: Who asks for what, so one caller's key never returns another's answer.
        request: What was asked. The same key with something else is refused.
        work: Does it and returns a JSON-ready answer. When it raises, the key is free again.
    """
    if not key:
        return work(), False
    name, request_hash = _hash(scope, key[:MAX_KEY_CHARS]), _hash(json.dumps(request, sort_keys=True, default=str))
    if (stored := _claim(name, request_hash)) is not None:
        return stored, True
    try:
        answer = work()
    except BaseException:
        with session_scope() as session:
            session.execute(delete(IdempotencyKey).where(IdempotencyKey.key == name))
        raise
    with session_scope() as session:
        session.execute(update(IdempotencyKey).where(IdempotencyKey.key == name).values(
            response_encrypted=encrypt_secret(json.dumps(answer, default=str)),
            expires_at=datetime.now(UTC) + KEEP))
    return answer, False
