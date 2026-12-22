"""robots.txt compliance with per-host caching."""

from __future__ import annotations

import threading
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests


class RobotsChecker:
    def __init__(self, user_agent: str, timeout: float = 10.0, session: requests.Session | None = None):
        self.user_agent = user_agent
        self.timeout = timeout
        self.session = session or requests.Session()
        self._owns_session = session is None
        self._cache: dict[str, RobotFileParser | None] = {}
        self._lock = threading.Lock()

    def _load(self, base: str) -> RobotFileParser | None:
        with self._lock:
            if base in self._cache:
                return self._cache[base]
        parser: RobotFileParser | None = RobotFileParser()
        try:
            resp = self.session.get(f"{base}/robots.txt", timeout=self.timeout, headers={"User-Agent": self.user_agent})
            if resp.status_code >= 400:
                parser = None  # no robots.txt (or unreadable) -> allowed
            else:
                parser.parse(resp.text.splitlines())
        except requests.RequestException:
            parser = None
        with self._lock:
            self._cache[base] = parser
        return parser

    def allowed(self, url: str) -> bool:
        p = urlparse(url)
        if p.scheme not in ("http", "https"):
            return False
        parser = self._load(f"{p.scheme}://{p.netloc}")
        return True if parser is None else parser.can_fetch(self.user_agent, url)

    def close(self) -> None:
        if self._owns_session:
            self.session.close()
