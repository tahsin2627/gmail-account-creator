"""SQLite store. Async-friendly wrapper over stdlib sqlite3."""
from __future__ import annotations

import asyncio
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 8000;

CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY,
  status TEXT NOT NULL DEFAULT 'pending',
  engine TEXT,
  email TEXT, password TEXT,
  first_name TEXT, last_name TEXT, birthday TEXT, gender TEXT,
  username TEXT,
  recovery_email TEXT, recovery_token TEXT,
  proxy TEXT, country TEXT,
  phone TEXT, sms_provider TEXT, sms_order_id TEXT,
  skip_result TEXT,
  skip_attempts INTEGER DEFAULT 0,
  validated INTEGER DEFAULT 0,
  locked INTEGER DEFAULT 0,
  qr_wall INTEGER DEFAULT 0,
  attempts INTEGER DEFAULT 0,
  last_error TEXT,
  created_at TEXT DEFAULT (datetime('now')),
  updated_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, id);

CREATE TABLE IF NOT EXISTS proxies (
  proxy TEXT PRIMARY KEY,
  source TEXT,
  country TEXT,
  alive INTEGER DEFAULT 0,
  google_ok INTEGER DEFAULT 0,
  success INTEGER DEFAULT 0,
  fail INTEGER DEFAULT 0,
  skips INTEGER DEFAULT 0,
  forced INTEGER DEFAULT 0,
  last_checked TEXT,
  last_used TEXT,
  cooldown_until TEXT,
  retired INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_proxies_pick
  ON proxies(retired, google_ok, cooldown_until);

CREATE TABLE IF NOT EXISTS sources (
  name TEXT PRIMARY KEY,
  fetched INTEGER DEFAULT 0,
  yielded INTEGER DEFAULT 0,
  alive INTEGER DEFAULT 0,
  trusted INTEGER DEFAULT 0,
  last_ok TEXT,
  last_error TEXT
);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  job_id INTEGER,
  kind TEXT NOT NULL,
  detail TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind, created_at);
"""


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def init(self) -> None:
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    async def execute(self, sql: str, params: Iterable[Any] = ()) -> None:
        async with self._lock:
            await asyncio.to_thread(self._execute_sync, sql, tuple(params))

    def _execute_sync(self, sql: str, params: tuple) -> None:
        with self._conn() as conn:
            conn.execute(sql, params)

    async def query(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        async with self._lock:
            return await asyncio.to_thread(self._query_sync, sql, tuple(params))

    def _query_sync(self, sql: str, params: tuple) -> list[dict]:
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    async def one(self, sql: str, params: Iterable[Any] = ()) -> dict | None:
        rows = await self.query(sql, params)
        return rows[0] if rows else None

    async def scalar(self, sql: str, params: Iterable[Any] = ()) -> Any:
        row = await self.one(sql, params)
        return next(iter(row.values())) if row else None

    async def event(self, kind: str, detail: str = "", job_id: int | None = None) -> None:
        await self.execute(
            "INSERT INTO events (job_id, kind, detail) VALUES (?,?,?)",
            (job_id, kind, detail),
        )
