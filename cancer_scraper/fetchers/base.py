from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import FetchResult


class Fetcher(ABC):
    """Strategy interface: every access method returns a classified FetchResult."""

    @abstractmethod
    def fetch(self, url: str) -> FetchResult: ...

    def close(self) -> None:  # pragma: no cover - optional
        pass
