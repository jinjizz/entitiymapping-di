"""How answers travel: shared caching for the public website, and doing a repeated request only once."""

import hashlib
import json
from collections.abc import Callable
from typing import Annotated

from fastapi import Header, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder

from propdocs_core import cache, idempotency

IdempotencyKey = Annotated[str | None, Header(max_length=idempotency.MAX_KEY_CHARS)]
# Any cache in between may keep a copy, but must ask us whether it is still right before it uses it.
ALWAYS_ASK = "public, no-cache"


def unchanged(request: Request, etag: str) -> bool:
    """Whether the caller already has this version."""
    held = request.headers.get("if-none-match", "")
    return etag in (part.strip().removeprefix("W/") for part in held.split(","))


def public_answer(request: Request, what: str, compute: Callable[[], object],
                  headers_of: Callable[[dict], dict[str, str]] = lambda _: {}) -> Response:
    """An answer for the public website, from the shared cache when nothing it depends on has changed.

    ``what`` names the question completely: two questions with the same name get the same answer. ``headers_of`` may
    take entries out of the value and turn them into headers."""
    name = hashlib.sha256(what.encode()).hexdigest()[:32]
    value, hit = cache.fetch(cache.LISTINGS, name, lambda: jsonable_encoder(compute()))
    extra = headers_of(value)
    body = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
    headers = {**extra, "ETag": etag, "Cache-Control": ALWAYS_ASK, "X-Cache": "HIT" if hit else "MISS"}
    if unchanged(request, etag):
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json", headers=headers)


def answer_once(response: Response, key: str | None, scope: str, asked: dict, work: Callable[[], dict]) -> dict:
    """Do ``work`` once per Idempotency-Key; a repeat gets the first answer, marked ``Idempotent-Replayed``."""
    try:
        answer, repeated = idempotency.once(key, scope, asked, lambda: jsonable_encoder(work()))
    except idempotency.KeyReusedError as exc:
        raise HTTPException(422, "this Idempotency-Key was used for a different request") from exc
    except idempotency.StillRunningError as exc:
        raise HTTPException(409, "the same request is still being worked on", headers={"Retry-After": "2"}) from exc
    if repeated:
        response.headers["Idempotent-Replayed"] = "true"
    return answer
