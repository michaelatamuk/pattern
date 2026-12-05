"""Database access. SQLite is the v0 backend; Postgres is a documented seam.

Connections are opened per operation so the web threads, worker and CLI never share
one. Writes take a process-wide lock; multi-statement writes use ``BEGIN IMMEDIATE``.
This is a single-user design, not a connection pool.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.errors import ConfigError, Unavailable

WRITE_LOCK = threading.RLock()
_SQLITE_TIMEOUT = 10.0


class Database:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.dialect = "sqlite"
        if settings.database_url.startswith(("postgresql://", "postgres://")):
            raise ConfigError(
                "Postgres is an optional, not-yet-implemented backend in v0. "
                "Use SQLite (PATTERN_DATABASE_URL=sqlite:///...) or contribute the adapter."
            )
        settings.db_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self.settings.db_path,
            timeout=_SQLITE_TIMEOUT,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA synchronous=NORMAL")
        with suppress(sqlite3.OperationalError):
            conn.execute("PRAGMA journal_mode=WAL")
        return conn

    @staticmethod
    def _row(row: Any) -> dict[str, Any]:
        return {} if row is None else dict(row)

    @staticmethod
    def _close(conn: sqlite3.Connection) -> None:
        with suppress(Exception):
            conn.close()

    def query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        conn = self.connect()
        try:
            cursor = conn.execute(sql, params)
            return [self._row(row) for row in cursor.fetchall()]
        except sqlite3.Error as exc:
            raise Unavailable(f"Database read failed: {exc}") from exc
        finally:
            self._close(conn)

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> int:
        with WRITE_LOCK:
            conn = self.connect()
            try:
                cursor = conn.execute(sql, params)
                conn.commit()
                return int(cursor.rowcount)
            except sqlite3.Error as exc:
                conn.rollback()
                raise Unavailable(f"Database write failed: {exc}") from exc
            finally:
                self._close(conn)

    def executemany(self, sql: str, rows: list[tuple[Any, ...]]) -> int:
        with WRITE_LOCK:
            conn = self.connect()
            try:
                cursor = conn.executemany(sql, rows)
                conn.commit()
                return int(cursor.rowcount)
            except sqlite3.Error as exc:
                conn.rollback()
                raise Unavailable(f"Database write failed: {exc}") from exc
            finally:
                self._close(conn)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with WRITE_LOCK:
            conn = self.connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                self._close(conn)

    def backup(self, target: Path) -> Path:
        target.parent.mkdir(parents=True, exist_ok=True)
        with WRITE_LOCK:
            source = self.connect()
            destination = sqlite3.connect(target)
            try:
                source.execute("PRAGMA wal_checkpoint(FULL)")
                source.backup(destination)
                destination.commit()
            finally:
                destination.close()
                self._close(source)
        return target

    def health(self) -> dict[str, Any]:
        try:
            row = self.query_one("SELECT 1 AS ok")
            return {"ok": bool(row and row.get("ok")), "dialect": self.dialect, "path": str(self.settings.db_path)}
        except Exception as exc:  # pragma: no cover - defensive
            return {"ok": False, "dialect": self.dialect, "error": str(exc)}
