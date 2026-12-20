from cancer_scraper.detection import classify_response, parse_retry_after
from cancer_scraper.models import AccessStatus

LONG = "<html><body>" + "<p>" + "Cancer research content. " * 60 + "</p></body></html>"


def test_ok_page():
    status, _ = classify_response(200, LONG, {"Content-Type": "text/html"})
    assert status is AccessStatus.OK


def test_cloudflare_challenge_by_markers(fixture_text):
    html = fixture_text("cloudflare_challenge.html")
    status, reason = classify_response(403, html, {"Server": "cloudflare", "CF-RAY": "abc"})
    assert status is AccessStatus.CLOUDFLARE_CHALLENGE
    assert "Cloudflare" in reason


def test_cloudflare_challenge_by_header():
    status, _ = classify_response(403, "", {"cf-mitigated": "challenge"})
    assert status is AccessStatus.CLOUDFLARE_CHALLENGE


def test_cloudflare_served_normal_page_is_ok():
    status, _ = classify_response(200, LONG, {"Server": "cloudflare", "CF-RAY": "x"})
    assert status is AccessStatus.OK


def test_rate_limited():
    assert classify_response(429, "slow down", {})[0] is AccessStatus.RATE_LIMITED
    assert classify_response(503, "", {"Retry-After": "30"})[0] is AccessStatus.RATE_LIMITED


def test_blocked_and_not_found():
    assert classify_response(403, "<h1>Forbidden</h1>", {})[0] is AccessStatus.BLOCKED
    assert classify_response(404, "", {})[0] is AccessStatus.NOT_FOUND


def test_captcha():
    html = '<html><body><div class="g-recaptcha" data-sitekey="x"></div>Verify you are human</body></html>'
    assert classify_response(200, html, {})[0] is AccessStatus.CAPTCHA


def test_block_page_with_200():
    html = "<html><body><h1>Access Denied</h1><p>You don't have permission.</p></body></html>"
    assert classify_response(200, html, {})[0] is AccessStatus.BLOCKED


def test_needs_javascript():
    html = '<html><body><div id="root"></div><script src="a.js"></script><script src="b.js"></script><script>x()</script></body></html>'
    assert classify_response(200, html, {})[0] is AccessStatus.NEEDS_JAVASCRIPT


def test_server_error():
    assert classify_response(500, LONG, {})[0] is AccessStatus.ERROR


def test_parse_retry_after():
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime

    assert parse_retry_after("120") == 120.0
    assert parse_retry_after(None) is None
    assert parse_retry_after("garbage") is None
    future = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=60), usegmt=True)
    parsed = parse_retry_after(future)
    assert parsed is not None and 50.0 <= parsed <= 65.0
    assert parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0.0
