"""Testy AuthService. Hesla sa generuju za behu, ziadne literaly."""
import logging
import secrets
from datetime import datetime, timedelta, timezone

import pytest
from argon2 import PasswordHasher
from sqlalchemy import func, select

from app.core.security import hash_password, hash_session_token
from app.db.models.profile import Profile
from app.db.models.user import User, UserRole
from app.db.models.user_session import UserSession
from app.services.auth_service import AuthService
from app.services.errors import AuthenticationFailed, RateLimited
from app.services.login_rate_limiter import LoginRateLimiter

IP = "203.0.113.7"


class Clock:
    def __init__(self):
        self.now = datetime(2030, 1, 1, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


class MonoClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def password():
    return secrets.token_urlsafe(18)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def limiter(settings):
    return LoginRateLimiter(
        settings.login_max_attempts,
        settings.login_window_seconds,
        settings.login_lockout_seconds,
        clock=MonoClock(),
    )


@pytest.fixture
def make_user(session, password):
    def _make(username="patrik", active=True, pw=None, pw_hash=None):
        user = User(
            username=username,
            password_hash=pw_hash or hash_password(pw or password),
            role=UserRole.USER,
            is_active=active,
        )
        session.add(user)
        session.flush()
        session.add(Profile(user_id=user.id, display_name=username.capitalize()))
        session.commit()
        return user

    return _make


@pytest.fixture
def service(session, settings, limiter, clock):
    return AuthService(session, settings, limiter, clock)


def _count(session):
    return session.scalar(select(func.count()).select_from(UserSession))


def test_login_creates_single_session_with_hashed_token(service, session, make_user, password, clock):
    make_user()
    issued = service.login("patrik", password, IP)
    assert _count(session) == 1
    row = session.scalar(select(UserSession))
    assert row.token_hash == hash_session_token(issued.token) != issued.token
    assert issued.display_name == "Patrik"
    assert issued.expires_at == clock.now + timedelta(hours=service._settings.session_ttl_hours)


def test_username_case_insensitive(service, make_user, password):
    make_user()
    assert service.login("  PaTrik ", password, IP).user.username == "patrik"


def test_failed_logins_identical_and_create_nothing(service, session, make_user, password):
    make_user("patrik")
    make_user("neaktivny", active=False)
    errors = []
    wrong = secrets.token_urlsafe(12)
    for name, pw in [("nikto", password), ("patrik", wrong), ("neaktivny", password)]:
        with pytest.raises(AuthenticationFailed) as exc:
            service.login(name, pw, IP)
        errors.append((type(exc.value), str(exc.value), exc.value.message))
    assert len(set(errors)) == 1
    assert _count(session) == 0


def test_lockout_after_n_failures_even_with_correct_password(service, make_user, password, settings):
    make_user()
    wrong = secrets.token_urlsafe(12)
    for _ in range(settings.login_max_attempts):
        with pytest.raises(AuthenticationFailed):
            service.login("patrik", wrong, IP)
    with pytest.raises(RateLimited) as exc:
        service.login("patrik", password, IP)
    assert exc.value.retry_after_seconds > 0


def test_success_resets_user_counter(service, make_user, password, settings):
    make_user()
    wrong = secrets.token_urlsafe(12)
    for _ in range(settings.login_max_attempts - 1):
        with pytest.raises(AuthenticationFailed):
            service.login("patrik", wrong, IP)
    service.login("patrik", password, IP)
    for _ in range(settings.login_max_attempts - 1):
        with pytest.raises(AuthenticationFailed):
            service.login("patrik", wrong, IP)


def test_authenticate_token(service, make_user, password):
    make_user()
    issued = service.login("patrik", password, IP)
    current = service.authenticate_token(issued.token)
    assert current is not None
    assert (current.username, current.role, current.display_name) == ("patrik", "USER", "Patrik")
    assert service.authenticate_token(secrets.token_urlsafe(32)) is None
    assert service.authenticate_token(None) is None
    assert service.authenticate_token("") is None


def test_expired_session_does_not_authenticate(service, make_user, password, clock):
    make_user()
    issued = service.login("patrik", password, IP)
    clock.now += timedelta(hours=service._settings.session_ttl_hours, seconds=1)
    assert service.authenticate_token(issued.token) is None


def test_inactive_user_session_does_not_authenticate(service, session, make_user, password):
    user = make_user()
    issued = service.login("patrik", password, IP)
    user.is_active = False
    session.commit()
    assert service.authenticate_token(issued.token) is None


def test_logout_idempotent(service, session, make_user, password):
    make_user()
    issued = service.login("patrik", password, IP)
    service.logout(issued.token)
    assert service.authenticate_token(issued.token) is None
    assert _count(session) == 0
    service.logout(issued.token)
    service.logout(None)


def test_login_replaces_presented_session_and_purges_expired(
    service, session, make_user, password, clock
):
    make_user()
    old = service.login("patrik", password, IP)
    stale = service.login("patrik", password, IP)
    clock.now += timedelta(hours=service._settings.session_ttl_hours - 1)
    fresh = service.login("patrik", password, IP, current_token=stale.token)
    # old (expirovana vzhladom na 'now' nie je; zostava), stale zmazana
    assert service.authenticate_token(stale.token) is None
    assert service.authenticate_token(fresh.token) is not None
    assert service.authenticate_token(old.token) is not None
    clock.now += timedelta(hours=2)
    service.login("patrik", password, IP)
    hashes = set(session.scalars(select(UserSession.token_hash)))
    assert hash_session_token(old.token) not in hashes
    assert hash_session_token(fresh.token) in hashes


def test_rehash_on_success(service, session, make_user, password):
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(password)
    user = make_user(pw_hash=weak)
    service.login("patrik", password, IP)
    session.refresh(user)
    assert user.password_hash != weak
    assert user.password_hash.startswith("$argon2id$")
    from app.core.security import password_needs_rehash, verify_password

    assert not password_needs_rehash(user.password_hash)
    assert verify_password(password, user.password_hash)


def test_audit_logs_contain_no_secrets(service, make_user, password, caplog):
    make_user()
    wrong = secrets.token_urlsafe(12)
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(AuthenticationFailed):
            service.login("patrik", wrong, IP)
        issued = service.login("patrik", password, IP)
        service.authenticate_token(issued.token)
        service.logout(issued.token)
    text = caplog.text + " ".join(
        str(sorted((k, str(v)) for k, v in r.__dict__.items())) for r in caplog.records
    )
    for secret in (password, wrong, issued.token, hash_session_token(issued.token)):
        assert secret not in text
    events = [r.getMessage() for r in caplog.records if r.name == "app.audit"]
    assert events == ["login_failed", "login_success", "logout"]


def test_locked_logged_and_username_sanitized(service, make_user, caplog, settings):
    make_user()
    evil = "pa\ntrik\r" + "x" * 200
    wrong = secrets.token_urlsafe(12)
    with caplog.at_level(logging.INFO, logger="app.audit"):
        for _ in range(settings.login_max_attempts):
            with pytest.raises(AuthenticationFailed):
                service.login(evil, wrong, IP)
        with pytest.raises(RateLimited):
            service.login(evil, wrong, IP)
    recs = [r for r in caplog.records if r.name == "app.audit"]
    assert recs[-1].reason == "locked"
    for r in recs:
        assert "\n" not in r.username and "\r" not in r.username
        assert len(r.username) <= 64
