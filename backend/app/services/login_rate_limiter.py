"""Rate limiter prihlasovania v pamati procesu. Bez modulového stavu, bez FastAPI.

Kluce su retazce; pouzi `user_key(username)` a `ip_key(ip)`. Limit pre IP kluce je
`IP_LIMIT_MULTIPLIER` x vyssi. Stav sa neuklada trvalo (restart ho nuluje).
"""
from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable

from app.services.errors import RateLimited

IP_LIMIT_MULTIPLIER = 4
_IP_PREFIX = "ip:"
_SWEEP_EVERY = 64


class LoginRateLimiter:
    def __init__(
        self,
        max_attempts: int,
        window_seconds: float,
        lockout_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_attempts < 1 or window_seconds <= 0 or lockout_seconds <= 0:
            raise ValueError("Neplatne parametre rate limiteru.")
        self._max = max_attempts
        self._window = float(window_seconds)
        self._lockout = float(lockout_seconds)
        self._clock = clock
        self._lock = threading.Lock()
        self._failures: dict[str, list[float]] = {}
        self._locked_until: dict[str, float] = {}
        self._ops = 0

    @staticmethod
    def user_key(username: str) -> str:
        return "user:" + username.strip().lower()

    @staticmethod
    def ip_key(ip: str | None) -> str:
        return _IP_PREFIX + (ip or "unknown")

    def _limit_for(self, key: str) -> int:
        return self._max * IP_LIMIT_MULTIPLIER if key.startswith(_IP_PREFIX) else self._max

    def _sweep(self, now: float) -> None:
        for key in [k for k, until in self._locked_until.items() if until <= now]:
            del self._locked_until[key]
        for key in list(self._failures):
            recent = [t for t in self._failures[key] if now - t < self._window]
            if recent:
                self._failures[key] = recent
            else:
                del self._failures[key]

    def _tick(self, now: float) -> None:
        self._ops += 1
        if self._ops % _SWEEP_EVERY == 0:
            self._sweep(now)

    def check(self, *keys: str) -> None:
        """Vyhodi RateLimited, ak je aspon jeden kluc zablokovany."""
        with self._lock:
            now = self._clock()
            self._tick(now)
            worst = 0.0
            for key in keys:
                until = self._locked_until.get(key)
                if until is None:
                    continue
                if until <= now:
                    del self._locked_until[key]
                    continue
                worst = max(worst, until - now)
            if worst > 0:
                raise RateLimited(max(1, math.ceil(worst)))

    def register_failure(self, *keys: str) -> None:
        with self._lock:
            now = self._clock()
            self._tick(now)
            for key in keys:
                until = self._locked_until.get(key)
                if until is not None and until > now:
                    continue
                recent = [t for t in self._failures.get(key, []) if now - t < self._window]
                recent.append(now)
                if len(recent) >= self._limit_for(key):
                    self._locked_until[key] = now + self._lockout
                    self._failures.pop(key, None)
                else:
                    self._failures[key] = recent

    def register_success(self, *keys: str) -> None:
        with self._lock:
            for key in keys:
                self._failures.pop(key, None)
                self._locked_until.pop(key, None)
