"""Per-domain failure handling (circuit breaker) and politeness throttling.

* After ``threshold`` consecutive access denials/failures a domain is *opened*
  and skipped for ``cooldown`` seconds – we never hammer a site that refuses us.
* A server-provided ``Retry-After`` always takes precedence.
* ``wait_turn`` enforces a minimum interval between requests to the same domain.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from urllib.parse import urlparse

from .models import AccessStatus


def domain_of(url: str) -> str:
    return urlparse(url).netloc.lower()


@dataclass
class DomainState:
    consecutive_failures: int = 0
    blocked_until: float = 0.0
    last_status: AccessStatus | None = None
    last_request_at: float | None = None


class FailureTracker:
    def __init__(self, threshold: int = 2, cooldown: float = 900.0, min_interval: float = 0.0, clock=time.monotonic, sleeper=time.sleep):
        self.threshold = threshold
        self.cooldown = cooldown
        self.min_interval = min_interval
        self._clock = clock
        self._sleep = sleeper
        self._states: dict[str, DomainState] = {}
        self._lock = threading.Lock()

    def _state(self, domain: str) -> DomainState:
        return self._states.setdefault(domain, DomainState())

    # ---- circuit breaker -------------------------------------------------
    def can_attempt(self, url: str) -> bool:
        with self._lock:
            return self._clock() >= self._state(domain_of(url)).blocked_until

    def seconds_until_allowed(self, url: str) -> float:
        with self._lock:
            return max(0.0, self._state(domain_of(url)).blocked_until - self._clock())

    def record(self, url: str, status: AccessStatus, retry_after: float | None = None) -> None:
        with self._lock:
            # Local pre-flight skips did not hit the remote server; never count them
            # as domain failures or extend an existing cooldown window.
            if status in (AccessStatus.ROBOTS_DISALLOWED, AccessStatus.SKIPPED_FAILING_DOMAIN):
                return
            st = self._state(domain_of(url))
            st.last_status = status
            if status.is_success:
                st.consecutive_failures = 0
                st.blocked_until = 0.0
                return
            if status in (AccessStatus.NEEDS_JAVASCRIPT, AccessStatus.NOT_FOUND):
                st.consecutive_failures = 0
                return
            st.consecutive_failures += 1
            now = self._clock()
            if retry_after is not None:
                st.blocked_until = max(st.blocked_until, now + retry_after)
            # Hard denials (challenge / captcha / 403) open the circuit immediately.
            if status in (AccessStatus.CLOUDFLARE_CHALLENGE, AccessStatus.CAPTCHA, AccessStatus.BLOCKED) or (
                st.consecutive_failures >= self.threshold
            ):
                st.blocked_until = max(st.blocked_until, now + self.cooldown)

    def reset(self, url: str | None = None) -> None:
        with self._lock:
            if url is None:
                self._states.clear()
            else:
                self._states.pop(domain_of(url), None)

    def snapshot(self) -> dict[str, dict]:
        now = self._clock()
        with self._lock:
            return {
                d: {
                    "consecutive_failures": s.consecutive_failures,
                    "blocked_for_s": round(max(0.0, s.blocked_until - now), 1),
                    "last_status": s.last_status.value if s.last_status else None,
                }
                for d, s in self._states.items()
            }

    # ---- politeness ------------------------------------------------------
    def wait_turn(self, url: str) -> None:
        if self.min_interval <= 0:
            return
        with self._lock:
            st = self._state(domain_of(url))
            now = self._clock()
            wait = 0.0 if st.last_request_at is None else st.last_request_at + self.min_interval - now
            st.last_request_at = now + max(0.0, wait)
        if wait > 0:
            self._sleep(wait)
