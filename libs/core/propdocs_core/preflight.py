"""Refuse to run in production with the demo's settings.

The local stack is convenient on purpose: known passwords, one-click sign-in, cookies over plain HTTP. With
``PDR_ENVIRONMENT=production`` each of those stops the service at start-up, with a sentence saying what to set.
"""

from propdocs_core.config import SETTINGS, Settings

DEMO_VALUE_PREFIX = "dev-only"
MIN_SECRET_CHARS = 32


class UnsafeConfigurationError(RuntimeError):
    """The service is set up for a demo and was asked to run in production."""


def problems(settings: Settings = SETTINGS) -> list[str]:
    """What must change before this configuration may serve real documents. Empty outside production."""
    if settings.ENVIRONMENT != "production":
        return []
    found = []
    if settings.SECRET_KEY.startswith(DEMO_VALUE_PREFIX) or len(settings.SECRET_KEY) < MIN_SECRET_CHARS:
        found.append(f"PDR_SECRET_KEY must be a random value of at least {MIN_SECRET_CHARS} characters")
    if settings.DEMO_LOGIN:
        found.append("PDR_DEMO_LOGIN must be false: it signs anyone in as an administrator")
    if not settings.SESSION_COOKIE_SECURE:
        found.append("PDR_SESSION_COOKIE_SECURE must be true, with the console behind HTTPS")
    if settings.OBJECT_STORE == "s3" and settings.S3_SECRET_KEY.startswith(DEMO_VALUE_PREFIX):
        found.append("PDR_S3_SECRET_KEY still has the demo value")
    if settings.SERVICE_TOKEN.startswith(DEMO_VALUE_PREFIX):
        found.append("PDR_SERVICE_TOKEN still has the demo value")
    if settings.SCHEDULER == "airflow" and settings.AIRFLOW_URL and not settings.AIRFLOW_PASSWORD:
        found.append("PDR_AIRFLOW_PASSWORD must be set (and PDR_AIRFLOW_OPEN=False): Airflow is open to anyone")
    if "propdocs:propdocs@" in settings.DATABASE_URL:
        found.append("PDR_POSTGRES_PASSWORD still has the demo value")
    return found


def require_safe_configuration() -> None:
    """Call at start-up. Raises ``UnsafeConfigurationError`` listing everything to fix, not only the first."""
    if found := problems():
        raise UnsafeConfigurationError("not safe for production:\n  - " + "\n  - ".join(found))
