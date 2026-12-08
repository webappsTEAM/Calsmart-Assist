"""Thread-safe round-robin Gemini API key pool with automatic failover and reset."""
import logging
import threading
import time
from typing import Dict, List, Optional, Sequence, Tuple

from django.conf import settings
from google import genai

logger = logging.getLogger(__name__)


def mask_key(key: str) -> str:
    if not key:
        return '<empty>'
    if len(key) <= 14:
        return key[:4] + '...'
    return f'{key[:10]}...{key[-6:]}'


def is_key_switchable_error(exc: Exception) -> bool:
    """True when an exception indicates quota, rate limit, auth, or transient capacity on a specific key."""
    msg = str(exc or '').lower()
    markers = (
        '429',
        '402',
        '401',
        '403',
        'resource_exhausted',
        'quota',
        'rate limit',
        'rate_limit',
        'api_key_invalid',
        'api key not valid',
        'api key expired',
        'prepayment',
        'billing',
        'unavailable',
        '503',
        'permission_denied',
    )
    return any(m in msg for m in markers)


class GeminiKeyPool:
    """Round-robin pool of Gemini API keys.

    - Assigns keys in round-robin order across requests.
    - Skips keys in temporary cooldown after a failure/limit error.
    - If every key is in cooldown/expired, clears cooldowns and restarts from key #1 (index 0).
    """

    def __init__(
        self,
        keys: Sequence[str],
        client_factory=None,
        time_fn=None,
        default_cooldown: float = 60.0,
        exhausted_cooldown: float = 300.0,
    ):
        seen = set()
        ordered: List[str] = []
        for raw in keys or ():
            k = (raw or '').strip()
            if k and k not in seen:
                seen.add(k)
                ordered.append(k)
        self.keys: Tuple[str, ...] = tuple(ordered)
        self._client_factory = client_factory or (lambda api_key: genai.Client(api_key=api_key))
        self._time = time_fn or time.monotonic
        self._default_cooldown = default_cooldown
        self._exhausted_cooldown = exhausted_cooldown
        self._lock = threading.Lock()
        self._cursor = 0
        self._cooldowns: Dict[int, float] = {}
        self._clients: Dict[str, object] = {}

    @classmethod
    def from_settings(cls) -> 'GeminiKeyPool':
        keys = list(getattr(settings, 'GEMINI_API_KEYS', ()) or ())
        single = (getattr(settings, 'GEMINI_API_KEY', '') or '').strip()
        if single and single not in keys:
            keys.append(single)
        return cls(keys)

    @property
    def size(self) -> int:
        return len(self.keys)

    def acquire_key_order(self) -> List[Tuple[int, str]]:
        """Return [(1-based index, api_key), ...] starting from the next round-robin slot.

        If all keys are cooled down/expired, resets all cooldowns and starts from key #1.
        """
        if not self.keys:
            return []
        with self._lock:
            now = self._time()
            n = len(self.keys)
            # Prune expired cooldowns
            for idx in [i for i, until in self._cooldowns.items() if until <= now]:
                del self._cooldowns[idx]

            # If all keys are currently in cooldown, reset and restart from key #1 (index 0)
            if len(self._cooldowns) >= n:
                logger.warning("All %d Gemini API keys exhausted/cooled down; resetting pool and restarting from key #1.", n)
                self._cooldowns.clear()
                self._cursor = 0

            start = self._cursor % n
            # Find first available key from `start` in round-robin order
            available = []
            for offset in range(n):
                idx = (start + offset) % n
                if idx not in self._cooldowns:
                    available.append((idx + 1, self.keys[idx]))

            if not available:
                # Defensive fallback: reset and start from key #1
                self._cooldowns.clear()
                self._cursor = 1 % n
                return [(i + 1, k) for i, k in enumerate(self.keys)]

            # Advance round-robin cursor past the primary key chosen for this turn
            first_zero_idx = available[0][0] - 1
            self._cursor = (first_zero_idx + 1) % n
            return available

    def mark_failed(self, one_based_idx: int, exc: Optional[Exception] = None):
        """Put a key in temporary cooldown so subsequent turns/retries rotate past it."""
        if not self.keys:
            return
        idx = one_based_idx - 1
        if idx < 0 or idx >= len(self.keys):
            return
        msg = str(exc or '').lower()
        is_hard = any(m in msg for m in ('402', '401', '403', 'resource_exhausted', 'api_key_invalid', 'prepayment', 'billing'))
        ttl = self._exhausted_cooldown if is_hard else self._default_cooldown
        with self._lock:
            self._cooldowns[idx] = self._time() + ttl
        logger.warning(
            "Gemini key #%d/%d (%s) failed (%s); cooling down for %.0fs.",
            one_based_idx, len(self.keys), mask_key(self.keys[idx]),
            (str(exc)[:120] if exc else 'error'), ttl,
        )

    def get_client(self, api_key: str):
        with self._lock:
            client = self._clients.get(api_key)
            if client is None:
                client = self._client_factory(api_key)
                self._clients[api_key] = client
            return client
