"""Domenove vynimky sluzieb (bez FastAPI). Routery ich mapuju na AppError."""
from __future__ import annotations


class ServiceError(Exception):
    """Spolocny predok domenovych chyb."""


class AuthenticationFailed(ServiceError):
    """Neplatne prihlasovacie udaje alebo session (zamerne bez detailu)."""

    def __init__(self, message: str = "Neplatné prihlasovacie údaje.") -> None:
        super().__init__(message)
        self.message = message


class RateLimited(ServiceError):
    """Prilis vela pokusov; klient ma pockat `retry_after_seconds`."""

    def __init__(self, retry_after_seconds: int, message: str = "Príliš veľa pokusov.") -> None:
        super().__init__(message)
        self.retry_after_seconds = max(1, int(retry_after_seconds))
        self.message = message


class NotFound(ServiceError):
    def __init__(self, message: str = "Záznam sa nenašiel.") -> None:
        super().__init__(message)
        self.message = message


class ValidationFailed(ServiceError):
    def __init__(self, message: str = "Neplatný vstup.") -> None:
        super().__init__(message)
        self.message = message
