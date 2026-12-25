"""The shared cache (Valkey or Redis) and what keeps it honest.

One rule comes first: a document taken off the website is gone at once. So nothing is cached by time alone. Every key
carries the *generation* of its namespace, and any commit that touches what the website shows starts a new one, from
whichever service it came. Old answers are never looked at again and expire by themselves.

The cache is optional. Without ``CACHE_URL``, or while the server does not answer, callers compute as if it were not
there. Files are never served from here: whether a document is public is asked of the database every time.
"""

import json
import logging
import threading
import time
from collections.abc import Callable
from functools import lru_cache

import redis
from sqlalchemy import event
from sqlalchemy.orm import ORMExecuteState, Session

from propdocs_core.config import SETTINGS

LOG = logging.getLogger(__name__)
LISTINGS = "listings"  # everything the public website reads
PREFIX = "propdocs"
TIMEOUT_SECONDS = 0.25  # a slow cache is worse than none
RETRY_AFTER_SECONDS = 5.0
WATCHED_TABLES = frozenset({"PROPERTIES", "ASSIGNMENTS", "SITE_CONTENT"})
_TOUCHED = "cache_touched"


class _Breaker:
    """After a failure leave the server alone for a moment, so an outage costs one timeout and not one per request."""

    def __init__(self) -> None:
        self._closed_until = 0.0

    def open(self) -> bool:
        return time.monotonic() >= self._closed_until

    def trip(self, exc: Exception) -> None:
        if self.open():
            LOG.warning("cache unavailable, working without it: %s", exc.__class__.__name__)
        self._closed_until = time.monotonic() + RETRY_AFTER_SECONDS


BREAKER = _Breaker()


@lru_cache(maxsize=1)
def _client(url: str) -> redis.Redis:
    return redis.Redis.from_url(url, socket_timeout=TIMEOUT_SECONDS, socket_connect_timeout=TIMEOUT_SECONDS,
                                health_check_interval=30, decode_responses=True)


def _try(action: Callable[[redis.Redis], object]) -> object | None:
    """The answer, or None when there is no cache or it does not answer."""
    if not SETTINGS.CACHE_URL or not BREAKER.open():
        return None
    try:
        return action(_client(SETTINGS.CACHE_URL))
    except (redis.RedisError, OSError) as exc:
        BREAKER.trip(exc)
        return None


def fetch(namespace: str, key: str, compute: Callable[[], dict]) -> tuple[dict, bool]:
    """A JSON-ready value and whether it came from the cache."""
    generation = _try(lambda c: c.get(f"{PREFIX}:gen:{namespace}") or "0")
    if generation is None:
        return compute(), False
    name = f"{PREFIX}:{namespace}:{generation}:{key}"
    stored = _try(lambda c: c.get(name))
    if stored is not None:
        return json.loads(stored), True
    value = compute()
    _try(lambda c: c.set(name, json.dumps(value, default=str), ex=SETTINGS.CACHE_TTL_SECONDS))
    return value, False


def forget(namespace: str) -> None:
    """Start a new generation: nothing cached before this is used again."""
    _try(lambda c: c.incr(f"{PREFIX}:gen:{namespace}"))


def status() -> dict:
    """For System health."""
    if not SETTINGS.CACHE_URL:
        return {"configured": False, "healthy": True, "detail": "No shared cache: rate limits count per process"}
    try:
        _client(SETTINGS.CACHE_URL).ping()
        return {"configured": True, "healthy": True, "detail": "Shared by every backend"}
    except (redis.RedisError, OSError) as exc:
        return {"configured": True, "healthy": False,
                "detail": f"Not answering ({exc.__class__.__name__}): slower, still correct"}


# ---- any commit that changes what the website shows starts a new generation ---------------------------------


@event.listens_for(Session, "after_flush")
def _note_changed_rows(session: Session, _context) -> None:  # noqa: ANN001
    if any(getattr(row, "__tablename__", "") in WATCHED_TABLES
           for rows in (session.new, session.dirty, session.deleted) for row in rows):
        session.info[_TOUCHED] = True


@event.listens_for(Session, "do_orm_execute")
def _note_changed_sets(state: ORMExecuteState) -> None:
    if (state.is_update or state.is_delete or state.is_insert) and \
            state.bind_mapper is not None and state.bind_mapper.local_table.name in WATCHED_TABLES:
        state.session.info[_TOUCHED] = True


@event.listens_for(Session, "after_commit")
def _new_generation(session: Session) -> None:
    if session.info.pop(_TOUCHED, False):
        forget(LISTINGS)


@event.listens_for(Session, "after_rollback")
def _nothing_changed(session: Session) -> None:
    session.info.pop(_TOUCHED, None)


# ---- rate limits --------------------------------------------------------------------------------------------

_LOCAL: dict[str, tuple[int, int]] = {}
_LOCAL_LOCK = threading.Lock()
_LOCAL_MAX = 50_000


def _count_here(name: str, window: int) -> int:
    with _LOCAL_LOCK:
        if len(_LOCAL) >= _LOCAL_MAX:  # a flood of new addresses must not fill the memory
            for stale in [k for k, (w, _) in _LOCAL.items() if w != window] or list(_LOCAL):
                _LOCAL.pop(stale, None)
        seen_window, count = _LOCAL.get(name, (window, 0))
        count = count + 1 if seen_window == window else 1
        _LOCAL[name] = (window, count)
        return count


def allow(what: str, who: str, limit: int, seconds: int) -> bool:
    """Count one attempt. False once ``who`` made more than ``limit`` in this window of ``seconds``.

    Counted across all replicas with a cache, otherwise in this process: weaker, never off."""
    window = int(time.time() // seconds)
    name = f"{PREFIX}:rate:{what}:{who}:{window}"

    def count(client: redis.Redis) -> int:
        pipe = client.pipeline(transaction=True)
        pipe.incr(name)
        pipe.expire(name, seconds)
        return int(pipe.execute()[0])

    found = _try(count)
    return (found if found is not None else _count_here(f"{what}:{who}", window)) <= limit
