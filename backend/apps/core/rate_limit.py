"""Shared, atomic fixed-window rate limiting for security-sensitive endpoints.

Backends (settings.RATE_LIMIT_BACKEND):

* ``redis`` — the production backend. One Lua script checks every counter of a
  request and increments them all only if none is at its limit, setting the
  window TTL atomically on first use. Counters are therefore shared by every
  gunicorn worker, container and host using the same Redis, and concurrent
  requests cannot overshoot a limit or leave a counter without expiry.
* ``local`` — development and automated tests only. Uses the Django cache
  under a process lock (atomic within one process). settings.py refuses to
  start in production with this backend.

Failure behaviour: if Redis cannot be reached, ``RateLimitUnavailable`` is
raised and the protected endpoint answers 503 (fail closed). Limits never
silently become unlimited and never fall back to process-local counters.

Keys are ``<prefix>:<scope>:<sha256(identifier)>`` so emails, usernames and
addresses are not stored in Redis in clear text.
"""
import hashlib
import threading
from dataclasses import dataclass

from django.conf import settings

_LUA_CONSUME = """
local limit = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
for i, key in ipairs(KEYS) do
  local current = tonumber(redis.call('GET', key) or '0')
  if current >= limit then
    local ttl = redis.call('PTTL', key)
    if ttl < 0 then
      redis.call('PEXPIRE', key, window_ms)
      ttl = window_ms
    end
    return {0, i, ttl}
  end
end
for _, key in ipairs(KEYS) do
  local value = redis.call('INCR', key)
  if value == 1 or redis.call('PTTL', key) < 0 then
    redis.call('PEXPIRE', key, window_ms)
  end
end
return {1, 0, 0}
"""

_LUA_REFUND = """
for _, key in ipairs(KEYS) do
  local value = tonumber(redis.call('GET', key) or '0')
  if value > 0 then redis.call('DECR', key) end
end
return 1
"""


class RateLimitUnavailable(Exception):
    """The shared rate-limit store cannot be reached; protected operations must fail closed."""


@dataclass(frozen=True)
class Decision:
    allowed: bool
    retry_after_seconds: int = 0


def key(scope, identifier) -> str:
    digest = hashlib.sha256(str(identifier).casefold().encode('utf-8')).hexdigest()
    prefix = getattr(settings, 'RATE_LIMIT_KEY_PREFIX', 'calsmart:rl')
    return f'{prefix}:{scope}:{digest}'


class _RedisBackend:
    def __init__(self, url):
        import redis
        self._client = redis.Redis.from_url(
            url, socket_connect_timeout=float(getattr(settings, 'RATE_LIMIT_REDIS_TIMEOUT', 0.5)),
            socket_timeout=float(getattr(settings, 'RATE_LIMIT_REDIS_TIMEOUT', 0.5)),
            retry_on_timeout=False, health_check_interval=30)
        self._consume = self._client.register_script(_LUA_CONSUME)
        self._refund = self._client.register_script(_LUA_REFUND)

    def _call(self, fn, *args, **kwargs):
        import redis
        try:
            return fn(*args, **kwargs)
        except redis.RedisError as exc:  # connection, timeout, auth, script errors
            raise RateLimitUnavailable(type(exc).__name__) from None

    def consume(self, keys, limit, window):
        allowed, _, ttl_ms = self._call(self._consume, keys=list(keys), args=[limit, int(window * 1000)])
        return Decision(bool(allowed), 0 if allowed else max(1, -(-int(ttl_ms) // 1000)))

    def refund(self, keys):
        self._call(self._refund, keys=list(keys))

    def reset(self, keys):
        self._call(self._client.delete, *keys)

    def ping(self):
        self._call(self._client.ping)


class _LocalBackend:
    _lock = threading.Lock()

    def consume(self, keys, limit, window):
        from django.core.cache import cache
        with self._lock:
            if any(cache.get(k, 0) >= limit for k in keys):
                return Decision(False, int(window))
            for k in keys:
                if not cache.add(k, 1, timeout=window):
                    cache.incr(k)  # keeps the window's original expiry
            return Decision(True)

    def refund(self, keys):
        from django.core.cache import cache
        with self._lock:
            for k in keys:
                if cache.get(k, 0) > 0:
                    cache.decr(k)

    def reset(self, keys):
        from django.core.cache import cache
        with self._lock:
            cache.delete_many(list(keys))

    def ping(self):
        return None


_backends = {}
_backends_lock = threading.Lock()

def _backend():
    name = getattr(settings, 'RATE_LIMIT_BACKEND', 'local')
    if name == 'local':
        return _LocalBackend()
    if name != 'redis':
        raise RateLimitUnavailable('unknown backend')
    url = getattr(settings, 'RATE_LIMIT_REDIS_URL', '')
    if not url:
        raise RateLimitUnavailable('no Redis URL')
    with _backends_lock:
        if url not in _backends:
            _backends[url] = _RedisBackend(url)
        return _backends[url]


def status():
    """Readiness view of the shared counter store: (backend name, reachable)."""
    name = getattr(settings, 'RATE_LIMIT_BACKEND', 'local')
    try:
        _backend().ping()
        return name, True
    except RateLimitUnavailable:
        return name, False


def consume(keys, limit, window) -> Decision:
    """Atomically admit one request against every key, or refuse without counting it."""
    return _backend().consume(tuple(keys), int(limit), int(window))


def refund(keys):
    """Return a previously consumed slot (e.g. a successful staff login from an address)."""
    _backend().refund(tuple(keys))


def reset(keys):
    _backend().reset(tuple(keys))


def unavailable_response():
    from rest_framework import status
    from rest_framework.response import Response
    return Response({'error': 'This service is temporarily unavailable. Please try again shortly.',
                     'code': 'rate_limit_unavailable'},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE, headers={'Retry-After': '30'})
