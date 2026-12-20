"""Classify HTTP / browser responses into an :class:`AccessStatus`.

This module *detects* anti-bot protection so the system can stop and switch to
an alternative source. It deliberately contains no evasion logic.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from bs4 import BeautifulSoup

from .models import AccessStatus

CLOUDFLARE_MARKERS = (
    "cf-browser-verification",
    "cf_chl_opt",
    "challenge-platform",
    "cf-challenge",
    "just a moment...",
    "checking your browser before accessing",
    "attention required! | cloudflare",
    "enable javascript and cookies to continue",
)
CAPTCHA_MARKERS = (
    "g-recaptcha",
    "h-captcha",
    "hcaptcha.com",
    "cf-turnstile",
    "challenges.cloudflare.com/turnstile",
    "verify you are human",
    "are you a robot",
)
BLOCK_MARKERS = (
    "access denied",
    "request blocked",
    "you have been blocked",
    "forbidden",
    "unusual traffic",
)
JS_REQUIRED_MARKERS = (
    "please enable javascript",
    "you need to enable javascript",
    "javascript is required",
    "this app works best with javascript",
)


def _lower_headers(headers: Mapping[str, str] | None) -> dict[str, str]:
    return {k.lower(): str(v) for k, v in (headers or {}).items()}


def parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    # HTTP-date form
    from email.utils import parsedate_to_datetime
    from datetime import datetime, timezone

    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (dt - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return None


def visible_text_from_soup(soup: BeautifulSoup) -> str:
    """Extract collapsed visible text from an already-parsed BeautifulSoup tree (mutates tree)."""
    for tag in soup(["script", "style", "noscript", "template", "svg"]):
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


def visible_text(html: str) -> str:
    return visible_text_from_soup(BeautifulSoup(html or "", "lxml"))


def is_cloudflare(headers: Mapping[str, str] | None) -> bool:
    h = _lower_headers(headers)
    return "cf-ray" in h or h.get("server", "").lower() == "cloudflare" or "cf-mitigated" in h


def classify_response(
    http_status: int | None,
    html: str,
    headers: Mapping[str, str] | None = None,
    min_content_chars: int = 400,
) -> tuple[AccessStatus, str]:
    """Return ``(status, human readable reason)`` for a response."""
    h = _lower_headers(headers)
    body = (html or "").lower()
    head = body[:20000]  # markers live near the top; keeps this cheap on huge pages

    if h.get("cf-mitigated", "").lower() == "challenge":
        return AccessStatus.CLOUDFLARE_CHALLENGE, "cf-mitigated: challenge header present"

    if http_status == 429:
        return AccessStatus.RATE_LIMITED, "HTTP 429 Too Many Requests"
    if http_status == 503 and "retry-after" in h and not is_cloudflare(h):
        return AccessStatus.RATE_LIMITED, "HTTP 503 with Retry-After"

    if http_status in (403, 503) or is_cloudflare(h):
        if any(m in head for m in CLOUDFLARE_MARKERS):
            return AccessStatus.CLOUDFLARE_CHALLENGE, "Cloudflare challenge page detected"

    if any(m in head for m in CAPTCHA_MARKERS) and (
        http_status in (401, 403, 429, 503) or len(visible_text(html)) < 2000
    ):
        return AccessStatus.CAPTCHA, "CAPTCHA / human verification detected"

    if http_status == 404 or http_status == 410:
        return AccessStatus.NOT_FOUND, f"HTTP {http_status}"
    if http_status in (401, 403, 451):
        return AccessStatus.BLOCKED, f"HTTP {http_status}"
    if http_status is not None and http_status >= 500:
        return AccessStatus.ERROR, f"HTTP {http_status} server error"
    if http_status is not None and http_status >= 400:
        return AccessStatus.ERROR, f"HTTP {http_status}"

    text = visible_text(html)
    if len(text) < 600 and any(m in text.lower() for m in BLOCK_MARKERS):
        return AccessStatus.BLOCKED, "Block page detected in content"

    if len(text) < min_content_chars:
        if any(m in body for m in JS_REQUIRED_MARKERS) or body.count("<script") >= 3 or not text:
            return AccessStatus.NEEDS_JAVASCRIPT, f"Only {len(text)} visible chars; likely client-rendered"

    return AccessStatus.OK, "Content retrieved"
