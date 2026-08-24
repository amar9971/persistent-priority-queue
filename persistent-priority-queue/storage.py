

from __future__ import annotations

import json
import os
import tempfile
from abc import ABC, abstractmethod
from typing import Any


class StorageBackend(ABC):
    """Minimal interface every storage backend must implement."""

    @abstractmethod
    def load(self) -> list[dict[str, Any]]:
        """Return the full list of persisted items (possibly empty)."""
        raise NotImplementedError

    @abstractmethod
    def save(self, items: list[dict[str, Any]]) -> None:
        """Persist the full list of items, replacing whatever was stored."""
        raise NotImplementedError


class FileStorage(StorageBackend):
   

    def __init__(self, path: str):
        self.path = path
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, exist_ok=True)
        if not os.path.exists(self.path):
            self._atomic_write([])

    def load(self) -> list[dict[str, Any]]:
        if not os.path.exists(self.path):
            return []
        with open(self.path, "r", encoding="utf-8") as fh:
            content = fh.read().strip()
            if not content:
                return []
            return json.loads(content)

    def save(self, items: list[dict[str, Any]]) -> None:
        self._atomic_write(items)

    def _atomic_write(self, items: list[dict[str, Any]]) -> None:
        directory = os.path.dirname(os.path.abspath(self.path)) or "."
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".pq_tmp_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(items, fh, indent=2, default=str)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, self.path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


class PostgresStorage(StorageBackend):
   

    def __init__(self, dsn: str, table: str = "pq_items"):
        try:
            import psycopg2  # noqa: F401
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "psycopg2 is required for PostgresStorage. "
                "Install it with: pip install psycopg2-binary"
            ) from exc
        self._psycopg2 = psycopg2
        self.dsn = dsn
        self.table = table
        self._ensure_schema()

    def _connect(self):
        return self._psycopg2.connect(self.dsn)

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    CREATE TABLE IF NOT EXISTS {self.table} (
                        id TEXT PRIMARY KEY,
                        priority DOUBLE PRECISION NOT NULL,
                        value JSONB,
                        seq BIGINT NOT NULL
                    )
                    """
                )
            conn.commit()

    def load(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT id, priority, value, seq FROM {self.table}")
                rows = cur.fetchall()
        return [
            {"id": r[0], "priority": r[1], "value": r[2], "seq": r[3]}
            for r in rows
        ]

    def save(self, items: list[dict[str, Any]]) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(f"DELETE FROM {self.table}")
                if items:
                    args = [
                        (it["id"], it["priority"], json.dumps(it["value"]), it["seq"])
                        for it in items
                    ]
                    cur.executemany(
                        f"INSERT INTO {self.table} (id, priority, value, seq) "
                        f"VALUES (%s, %s, %s, %s)",
                        args,
                    )
            conn.commit()
