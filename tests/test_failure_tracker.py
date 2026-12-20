from cancer_scraper.failure_tracker import FailureTracker, domain_of
from cancer_scraper.models import AccessStatus


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def make(threshold=2, cooldown=100):
    clock = FakeClock()
    slept = []
    return FailureTracker(threshold, cooldown, min_interval=5, clock=clock, sleeper=slept.append), clock, slept


URL = "https://example.org/page"


def test_domain_of():
    assert domain_of("https://WWW.Example.org/a?b") == "www.example.org"


def test_success_keeps_domain_open():
    t, _, _ = make()
    t.record(URL, AccessStatus.OK)
    assert t.can_attempt(URL)


def test_hard_denial_opens_circuit_immediately():
    t, clock, _ = make()
    t.record(URL, AccessStatus.CLOUDFLARE_CHALLENGE)
    assert not t.can_attempt(URL)
    assert t.can_attempt("https://other.org/")  # other domains unaffected
    clock.t += 101
    assert t.can_attempt(URL)


def test_transient_failures_open_after_threshold():
    t, _, _ = make(threshold=2)
    t.record(URL, AccessStatus.TIMEOUT)
    assert t.can_attempt(URL)
    t.record(URL, AccessStatus.TIMEOUT)
    assert not t.can_attempt(URL)


def test_success_resets_counter():
    t, _, _ = make(threshold=2)
    t.record(URL, AccessStatus.TIMEOUT)
    t.record(URL, AccessStatus.OK)
    t.record(URL, AccessStatus.TIMEOUT)
    assert t.can_attempt(URL)


def test_retry_after_is_honoured():
    t, clock, _ = make(threshold=5, cooldown=10)
    t.record(URL, AccessStatus.RATE_LIMITED, retry_after=300)
    assert 299 <= t.seconds_until_allowed(URL) <= 300
    clock.t += 301
    assert t.can_attempt(URL)


def test_wait_turn_throttles_same_domain():
    t, _, slept = make()
    t.wait_turn(URL)          # first request: no wait
    t.wait_turn(URL)          # second request immediately after: must wait 5s
    assert slept == [5.0]


def test_snapshot_and_reset():
    t, _, _ = make()
    t.record(URL, AccessStatus.BLOCKED)
    snap = t.snapshot()
    assert snap["example.org"]["last_status"] == "blocked"
    t.reset(URL)
    assert t.can_attempt(URL)


def test_success_clears_open_circuit():
    t, _, _ = make()
    t.record(URL, AccessStatus.CLOUDFLARE_CHALLENGE)
    assert not t.can_attempt(URL)
    t.record(URL, AccessStatus.OK)  # e.g., Tier-2 browser succeeded
    assert t.can_attempt(URL)
    assert t.seconds_until_allowed(URL) == 0.0


def test_preflight_skips_do_not_open_or_extend_circuit():
    t, clock, _ = make(threshold=2, cooldown=100)
    t.record("https://robots.org/a", AccessStatus.ROBOTS_DISALLOWED)
    t.record("https://robots.org/b", AccessStatus.ROBOTS_DISALLOWED)
    assert t.can_attempt("https://robots.org/public")

    t.record(URL, AccessStatus.CLOUDFLARE_CHALLENGE)
    clock.t += 40
    t.record(URL, AccessStatus.SKIPPED_FAILING_DOMAIN)
    assert 59 <= t.seconds_until_allowed(URL) <= 60  # cooldown not reset to 100
    assert t.snapshot()["example.org"]["last_status"] == "cloudflare_challenge"


def test_wait_turn_first_call_at_zero_clock_does_not_sleep():
    slept = []
    t = FailureTracker(min_interval=5.0, clock=lambda: 0.0, sleeper=slept.append)
    t.wait_turn(URL)
    assert slept == []
