from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Record


class AlternativeSource(ABC):
    """An official / accessible data source used directly or when a page cannot be accessed.

    ``data_type`` is one of ``"trials"``, ``"papers"`` or ``"drugs"``. Several sources may
    serve the same data type; the pipeline tries them in order (fail-over) and, for
    drugs, merges their records (ChEMBL pharmacology + OpenFDA label).
    """

    name: str = "source"
    data_type: str = ""

    @abstractmethod
    def search(self, query: str = "", condition: str = "", limit: int = 20, **filters) -> list[Record]: ...

    @abstractmethod
    def get_by_ids(self, ids: list[str]) -> list[Record]: ...

    def close(self) -> None:  # pragma: no cover - optional
        pass
