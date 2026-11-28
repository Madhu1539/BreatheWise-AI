"""Rate limiting — slowapi + Redis (with in-memory fallback). Spec Section 53.1."""

import socket
from urllib.parse import urlparse

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config.settings import get_settings

settings = get_settings()


def _is_redis_up(url: str) -> bool:
    try:
        p = urlparse(url)
        host = p.hostname or "localhost"
        port = p.port or 6379
        s = socket.create_connection((host, port), timeout=0.2)
        s.close()
        return True
    except OSError:
        return False


storage_uri = settings.redis_url if _is_redis_up(settings.redis_url) else "memory://"
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=storage_uri,
    default_limits=["200/minute"],
)
RATE_LIMITS = {
    "login": "10/15minutes",
    "register": "5/hour",
    "refresh": "20/hour",
    "air_current": "60/minute",
    "questions": "30/minute",
    "impact_compare": "20/minute",
    "geocode": "30/minute",
}
