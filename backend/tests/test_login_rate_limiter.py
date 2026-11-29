import pytest

from app.services.errors import RateLimited
from app.services.login_rate_limiter import IP_LIMIT_MULTIPLIER, LoginRateLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def make(max_attempts=3, window=60, lockout=120):
    clock = FakeClock()
    return LoginRateLimiter(max_attempts, window, lockout, clock=clock), clock


def test_blocks_after_n_failures_with_positive_retry_after():
    lim, _ = make()
    key = lim.user_key("Alice")
    for _ in range(2):
        lim.check(key)
        lim.register_failure(key)
    lim.check(key)
    lim.register_failure(key)
    with pytest.raises(RateLimited) as exc:
        lim.check(key)
    assert exc.value.retry_after_seconds > 0
    assert exc.value.retry_after_seconds <= 120


def test_unblocks_after_lockout():
    lim, clock = make()
    key = lim.user_key("bob")
    for _ in range(3):
        lim.register_failure(key)
    with pytest.raises(RateLimited):
        lim.check(key)
    clock.now += 121
    lim.check(key)
    # po odblokovani sa pocita odznova
    lim.register_failure(key)
    lim.check(key)


def test_failures_outside_window_do_not_count():
    lim, clock = make()
    key = lim.user_key("bob")
    for _ in range(2):
        lim.register_failure(key)
        clock.now += 61
    lim.register_failure(key)
    lim.check(key)


def test_success_resets():
    lim, _ = make()
    key = lim.user_key("bob")
    lim.register_failure(key)
    lim.register_failure(key)
    lim.register_success(key)
    lim.register_failure(key)
    lim.register_failure(key)
    lim.check(key)


def test_success_does_not_unblock_other_key_and_keys_independent():
    lim, _ = make()
    a, b = lim.user_key("a"), lim.user_key("b")
    for _ in range(3):
        lim.register_failure(a)
    lim.check(b)
    with pytest.raises(RateLimited):
        lim.check(a)


def test_username_is_case_insensitive():
    assert LoginRateLimiter.user_key(" PatRik ") == LoginRateLimiter.user_key("patrik")


def test_ip_limit_is_higher():
    lim, _ = make()
    ip = lim.ip_key("192.0.2.1")
    for _ in range(3 * IP_LIMIT_MULTIPLIER - 1):
        lim.register_failure(ip)
    lim.check(ip)
    lim.register_failure(ip)
    with pytest.raises(RateLimited):
        lim.check(ip)


def test_check_multiple_keys_raises_if_any_blocked():
    lim, _ = make()
    a, ip = lim.user_key("a"), lim.ip_key("192.0.2.1")
    for _ in range(3):
        lim.register_failure(a)
    with pytest.raises(RateLimited):
        lim.check(ip, a)


def test_memory_is_cleaned():
    lim, clock = make()
    for i in range(200):
        lim.register_failure(lim.user_key(f"u{i}"))
    clock.now += 1000
    for _ in range(200):
        lim.check(lim.user_key("x"))
    assert lim._failures == {} and lim._locked_until == {}


def test_instances_do_not_share_state():
    l1, _ = make()
    l2, _ = make()
    key = l1.user_key("a")
    for _ in range(3):
        l1.register_failure(key)
    l2.check(key)


def test_invalid_params():
    with pytest.raises(ValueError):
        LoginRateLimiter(0, 1, 1)
