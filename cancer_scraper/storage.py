"""SQLite persistence plus CSV / JSON export.

Table schemas are generated from the dataclasses in :mod:`models`, and missing
columns are added automatically so older databases keep working after upgrades.
"""

from __future__ import annotations

import csv
import json
import sqlite3
import threading
from collections.abc import Iterable
from dataclasses import dataclass, fields
from datetime import datetime
from pathlib import Path
from typing import Any

from .failure_tracker import domain_of
from .models import CancerDrug, ClinicalTrial, FetchResult, PageData, ResearchPaper, utc_now


@dataclass(frozen=True)
class TableSpec:
    model: type
    pk: str
    search_cols: tuple[str, ...]
    order_by: str = "retrieved_at DESC"

    @property
    def columns(self) -> list[tuple[str, str]]:
        out = []
        for f in fields(self.model):
            t = str(f.type)
            sql = "TEXT"
            if t.startswith("list"):
                sql = "TEXT"
            elif "bool" in t or t.startswith("int"):
                sql = "INTEGER"
            elif t.startswith("float"):
                sql = "REAL"
            out.append((f.name, sql))
        return out

    @property
    def list_fields(self) -> tuple[str, ...]:
        return tuple(f.name for f in fields(self.model) if str(f.type).startswith("list"))


TABLES: dict[str, TableSpec] = {
    "trials": TableSpec(ClinicalTrial, "nct_id", ("title", "conditions", "interventions", "nct_id", "sponsor")),
    "papers": TableSpec(ResearchPaper, "paper_id", ("title", "abstract", "journal", "mesh_terms", "keywords", "paper_id", "authors")),
    "drugs": TableSpec(CancerDrug, "name", ("name", "brand_names", "synonyms", "mechanisms", "indications", "fda_indications")),
    "pages": TableSpec(PageData, "url", ("url", "title", "description", "keywords")),
}
MODEL_TABLE = {spec.model: name for name, spec in TABLES.items()}

ACCESS_LOG_COLUMNS = ("id", "url", "domain", "method", "status", "http_status", "elapsed_ms", "detail", "created_at")

ACCESS_LOG_SCHEMA = """
CREATE TABLE IF NOT EXISTS access_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT, domain TEXT, method TEXT, status TEXT, http_status INTEGER,
    elapsed_ms INTEGER, detail TEXT, created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_access_domain ON access_log(domain);
"""


class Storage:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.db_path, timeout=15.0, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        if self.db_path != ":memory:":
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
            self.conn.execute("PRAGMA busy_timeout=15000")
        self._create_schema()

    def _create_schema(self) -> None:
        for name, spec in TABLES.items():
            cols = ", ".join(f"{c} {t}{' PRIMARY KEY' if c == spec.pk else ''}" for c, t in spec.columns)
            self.conn.execute(f"CREATE TABLE IF NOT EXISTS {name} ({cols})")
            existing = {r[1] for r in self.conn.execute(f"PRAGMA table_info({name})")}
            for c, t in spec.columns:  # lightweight migration
                if c not in existing:
                    self.conn.execute(f"ALTER TABLE {name} ADD COLUMN {c} {t}")
        self.conn.executescript(ACCESS_LOG_SCHEMA)
        self.conn.commit()

    # ---- writes ----------------------------------------------------------
    def save(self, records: Iterable[Any]) -> int:
        """Insert-or-replace any mix of ClinicalTrial / ResearchPaper / CancerDrug / PageData."""
        n = 0
        with self._lock:
            for rec in records:
                table = MODEL_TABLE[type(rec)]
                spec = TABLES[table]
                d = rec.to_dict()
                for f in spec.list_fields:
                    d[f] = json.dumps(d[f], ensure_ascii=False)
                self.conn.execute(
                    f"INSERT OR REPLACE INTO {table} ({', '.join(d)}) VALUES ({', '.join('?' * len(d))})", list(d.values())
                )
                n += 1
            self.conn.commit()
        return n

    def save_trials(self, trials: Iterable[ClinicalTrial]) -> int:
        return self.save(trials)

    def save_page(self, page: PageData) -> None:
        self.save([page])

    def log_attempt(self, r: FetchResult) -> None:
        with self._lock:
            self.conn.execute(
                "INSERT INTO access_log (url, domain, method, status, http_status, elapsed_ms, detail, created_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (r.url, domain_of(r.url), r.method.value, r.status.value, r.http_status, r.elapsed_ms, r.detail[:500], utc_now()),
            )
            self.conn.commit()

    # ---- reads -----------------------------------------------------------
    @staticmethod
    def _decode(row: sqlite3.Row, list_fields: tuple[str, ...]) -> dict[str, Any]:
        d = dict(row)
        for f in list_fields:
            try:
                d[f] = json.loads(d[f]) if d.get(f) else []
            except (TypeError, json.JSONDecodeError):
                d[f] = []
        return d

    def get_records(self, table: str, search: str = "", limit: int | None = None, **equals: Any) -> list[dict[str, Any]]:
        if table not in TABLES:
            raise ValueError(f"Unknown table '{table}'. Choose from: {', '.join(TABLES)}")
        spec = TABLES[table]
        valid = {c for c, _ in spec.columns}
        sql, args = f"SELECT * FROM {table} WHERE 1=1", []
        if search:
            sql += " AND (" + " OR ".join(f"{c} LIKE ?" for c in spec.search_cols) + ")"
            args += [f"%{search}%"] * len(spec.search_cols)
        for col, val in equals.items():
            if val in (None, "") or col not in valid:
                continue
            sql += f" AND {col} = ?"
            args.append(val)
        sql += f" ORDER BY {spec.order_by}"
        if limit is not None:
            sql += " LIMIT ?"
            args.append(int(limit))
        with self._lock:
            return [self._decode(r, spec.list_fields) for r in self.conn.execute(sql, args)]

    def get_trials(self, search: str = "", status: str = "", limit: int | None = None) -> list[dict[str, Any]]:
        return self.get_records("trials", search, limit, status=status.upper() if status else "")

    def get_papers(self, search: str = "", limit: int | None = None) -> list[dict[str, Any]]:
        return self.get_records("papers", search, limit)

    def get_drugs(self, search: str = "", limit: int | None = None) -> list[dict[str, Any]]:
        return self.get_records("drugs", search, limit)

    def get_pages(self) -> list[dict[str, Any]]:
        return self.get_records("pages")

    def get_access_log(self, limit: int = 500) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self.conn.execute("SELECT * FROM access_log ORDER BY id DESC LIMIT ?", (limit,))]

    def access_stats(self) -> list[dict[str, Any]]:
        """Success rate per access method – the evaluation data for the research question."""
        with self._lock:
            rows = list(self.conn.execute(
                """SELECT method, COUNT(*) AS attempts,
                          SUM(CASE WHEN status='ok' THEN 1 ELSE 0 END) AS successes,
                          SUM(CASE WHEN status IN ('cloudflare_challenge','captcha') THEN 1 ELSE 0 END) AS challenges,
                          SUM(CASE WHEN status='blocked' THEN 1 ELSE 0 END) AS blocked,
                          SUM(CASE WHEN status='rate_limited' THEN 1 ELSE 0 END) AS rate_limited,
                          CAST(AVG(elapsed_ms) AS INTEGER) AS avg_ms
                   FROM access_log GROUP BY method ORDER BY method"""
            ))
        out = []
        for r in rows:
            d = dict(r)
            d["success_rate"] = round(100.0 * d["successes"] / d["attempts"], 1) if d["attempts"] else 0.0
            out.append(d)
        return out

    def counts(self) -> dict[str, int]:
        with self._lock:
            return {
                t: self.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in (*TABLES, "access_log")
            }

    def clear(self) -> None:
        """Delete all stored records and access log telemetry."""
        with self._lock:
            for t in (*TABLES, "access_log"):
                self.conn.execute(f"DELETE FROM {t}")
            self.conn.commit()

    # ---- export ----------------------------------------------------------
    def export(self, table: str, fmt: str, out_dir: str | Path) -> Path:
        if table not in (*TABLES, "access_log"):
            raise ValueError(f"Unknown table '{table}'. Choose from: {', '.join((*TABLES, 'access_log'))}")
        if fmt not in ("csv", "json"):
            raise ValueError("Format must be 'csv' or 'json'")
        rows = self.get_access_log(10**9) if table == "access_log" else self.get_records(table)
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{table}_{datetime.now():%Y%m%d_%H%M%S}.{fmt}"
        if fmt == "json":
            path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
        else:
            fieldnames = list(rows[0]) if rows else (
                list(ACCESS_LOG_COLUMNS) if table == "access_log" else [c for c, _ in TABLES[table].columns]
            )
            with path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=fieldnames)
                writer.writeheader()
                for r in rows:
                    writer.writerow({k: "; ".join(map(str, v)) if isinstance(v, list) else v for k, v in r.items()})
        return path

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    def __enter__(self) -> "Storage":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
