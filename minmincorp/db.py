"""SQLite storage: one file, WAL, versioned migrations. Stdlib only."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA_VERSION = 1

SCHEMA = r"""
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS departments (
  id TEXT PRIMARY KEY, code INTEGER UNIQUE, name TEXT NOT NULL, mission TEXT NOT NULL,
  head_agent TEXT, target_headcount INTEGER NOT NULL, reports_independently INTEGER NOT NULL DEFAULT 0,
  kpi_kind TEXT NOT NULL DEFAULT 'value'
);

CREATE TABLE IF NOT EXISTS agents (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, title TEXT NOT NULL, department TEXT NOT NULL REFERENCES departments(id),
  level INTEGER NOT NULL, manager TEXT REFERENCES agents(id), mission TEXT NOT NULL, responsibilities TEXT NOT NULL,
  goal_long TEXT NOT NULL, goal_short TEXT NOT NULL, specialty TEXT NOT NULL, system_prompt TEXT NOT NULL,
  skills TEXT NOT NULL, tools TEXT NOT NULL, model_tier TEXT NOT NULL, permissions TEXT NOT NULL,
  base_salary INTEGER NOT NULL, kpis TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'dormant', activity TEXT NOT NULL DEFAULT 'Offline',
  employment TEXT NOT NULL DEFAULT 'planned', created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_agents_dept ON agents(department);
CREATE INDEX IF NOT EXISTS ix_agents_mgr ON agents(manager);

CREATE TABLE IF NOT EXISTS agent_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT NOT NULL, kind TEXT NOT NULL,
  detail TEXT NOT NULL, ref TEXT, at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_hist_agent ON agent_history(agent, kind);

CREATE TABLE IF NOT EXISTS memories (
  id INTEGER PRIMARY KEY AUTOINCREMENT, tier INTEGER NOT NULL, scope TEXT NOT NULL,
  author TEXT NOT NULL, kind TEXT NOT NULL, content TEXT NOT NULL, source TEXT NOT NULL,
  confidence REAL NOT NULL, verified INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 1,
  sensitive INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL, superseded_by INTEGER
);
CREATE INDEX IF NOT EXISTS ix_mem_scope ON memories(tier, scope);

CREATE TABLE IF NOT EXISTS goals (
  id TEXT PRIMARY KEY, parent TEXT REFERENCES goals(id), objective TEXT NOT NULL, owner TEXT NOT NULL,
  expected_outcome TEXT NOT NULL, deadline TEXT, budget_mnc INTEGER NOT NULL DEFAULT 0,
  budget_vnd INTEGER NOT NULL DEFAULT 0, risk_limit TEXT NOT NULL DEFAULT '', dependencies TEXT NOT NULL DEFAULT '[]',
  success_criteria TEXT NOT NULL, evidence TEXT NOT NULL DEFAULT '[]', progress REAL NOT NULL DEFAULT 0,
  stop_conditions TEXT NOT NULL DEFAULT '[]', status TEXT NOT NULL DEFAULT 'active',
  created_at REAL NOT NULL, updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, goal TEXT REFERENCES goals(id), title TEXT NOT NULL, kind TEXT NOT NULL,
  payload TEXT NOT NULL DEFAULT '{}', assignee TEXT, reviewer TEXT, executor TEXT NOT NULL DEFAULT 'local',
  state TEXT NOT NULL, priority INTEGER NOT NULL DEFAULT 5, deps TEXT NOT NULL DEFAULT '[]',
  attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 3,
  lease_until REAL, not_before REAL, result TEXT, error TEXT, acceptance TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tasks_state ON tasks(state, priority);

CREATE TABLE IF NOT EXISTS task_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT NOT NULL, from_state TEXT, to_state TEXT NOT NULL,
  actor TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS dead_letter (
  task TEXT PRIMARY KEY, reason TEXT NOT NULL, at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, tx_id TEXT UNIQUE NOT NULL, kind TEXT NOT NULL,
  debit TEXT NOT NULL, credit TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount > 0),
  memo TEXT NOT NULL, ref TEXT, actor TEXT NOT NULL, at REAL NOT NULL,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL, sig TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS accounts (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, owner TEXT, balance INTEGER NOT NULL DEFAULT 0,
  frozen INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS payroll_runs (
  id TEXT PRIMARY KEY, period TEXT NOT NULL UNIQUE, status TEXT NOT NULL, lines TEXT NOT NULL,
  total INTEGER NOT NULL, computed_by TEXT, confirmed_by TEXT, verified_by TEXT, posted_at REAL,
  created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS kpi_scores (
  agent TEXT NOT NULL, period TEXT NOT NULL, achievement REAL NOT NULL, value_bonus INTEGER NOT NULL DEFAULT 0,
  initiative_bonus INTEGER NOT NULL DEFAULT 0, evidence TEXT NOT NULL, scored_by TEXT NOT NULL,
  PRIMARY KEY(agent, period)
);

CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY, action TEXT NOT NULL, level TEXT NOT NULL, requested_by TEXT NOT NULL,
  detail TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', decided_by TEXT, decided_at REAL,
  created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT,
  detail TEXT NOT NULL, level TEXT NOT NULL, decision TEXT NOT NULL, at REAL NOT NULL,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exceptions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, detail TEXT NOT NULL, needs_owner INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', at REAL NOT NULL, UNIQUE(kind, detail)
);

CREATE TABLE IF NOT EXISTS business_units (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, owner TEXT, channel TEXT NOT NULL, strategy TEXT NOT NULL,
  revenue_target_vnd INTEGER NOT NULL DEFAULT 0, profit_target_vnd INTEGER NOT NULL DEFAULT 0,
  budget_vnd INTEGER NOT NULL DEFAULT 0, budget_mnc INTEGER NOT NULL DEFAULT 0,
  risk_metrics TEXT NOT NULL, expand_criteria TEXT NOT NULL, stop_criteria TEXT NOT NULL,
  required_connectors TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'blocked'
);

CREATE TABLE IF NOT EXISTS opportunities (
  id TEXT PRIMARY KEY, unit TEXT, title TEXT NOT NULL, stage TEXT NOT NULL, thesis TEXT NOT NULL,
  data TEXT NOT NULL DEFAULT '{}', score REAL, decision TEXT, created_by TEXT NOT NULL,
  created_at REAL NOT NULL, updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS fin_entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, unit TEXT NOT NULL, category TEXT NOT NULL, stage TEXT NOT NULL,
  amount_vnd INTEGER NOT NULL, provenance TEXT NOT NULL, source TEXT NOT NULL, source_ref TEXT,
  occurred_at TEXT NOT NULL, recorded_at REAL NOT NULL, note TEXT NOT NULL DEFAULT '',
  UNIQUE(source, source_ref)
);

CREATE TABLE IF NOT EXISTS apps (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, purpose TEXT NOT NULL, repo TEXT, version TEXT NOT NULL,
  status TEXT NOT NULL, tests_passed INTEGER NOT NULL DEFAULT 0, owner TEXT, created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS improvements (
  id TEXT PRIMARY KEY, target TEXT NOT NULL, hypothesis TEXT NOT NULL, metric TEXT NOT NULL,
  baseline REAL, candidate REAL, higher_is_better INTEGER NOT NULL DEFAULT 1, min_gain REAL NOT NULL DEFAULT 0.0,
  status TEXT NOT NULL, proposed_by TEXT NOT NULL, reviewed_by TEXT, previous TEXT, applied TEXT,
  created_at REAL NOT NULL, updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS checkpoints (
  id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL, state TEXT NOT NULL, at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS schedules (
  name TEXT PRIMARY KEY, mode TEXT NOT NULL, every_s INTEGER NOT NULL, task_kind TEXT NOT NULL,
  payload TEXT NOT NULL DEFAULT '{}', enabled INTEGER NOT NULL DEFAULT 1, last_run REAL, max_per_day INTEGER NOT NULL DEFAULT 96
);

CREATE TABLE IF NOT EXISTS breakers (
  name TEXT PRIMARY KEY, failures INTEGER NOT NULL DEFAULT 0, open_until REAL
);

CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT NOT NULL, kind TEXT NOT NULL,
  task TEXT, goal TEXT, body TEXT NOT NULL, at REAL NOT NULL
);
"""


class DB:
    """Thread-safe thin wrapper. Every write goes through `tx()`."""

    def __init__(self, path: str | os.PathLike):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.conn.executescript(SCHEMA)
        if self.meta("schema_version") is None:
            self.set_meta("schema_version", str(SCHEMA_VERSION))

    @contextmanager
    def tx(self):
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            else:
                self.conn.execute("COMMIT")

    def q(self, sql: str, args=()):
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def one(self, sql: str, args=()):
        rows = self.q(sql, args)
        return rows[0] if rows else None

    def x(self, sql: str, args=()):
        with self._lock:
            return self.conn.execute(sql, args)

    def meta(self, k: str):
        r = self.one("SELECT v FROM meta WHERE k=?", (k,))
        return r["v"] if r else None

    def set_meta(self, k: str, v: str):
        self.x("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))

    def close(self):
        self.conn.close()


def now() -> float:
    return time.time()


def dumps(o) -> str:
    return json.dumps(o, ensure_ascii=False, sort_keys=True)


def loads(s, default=None):
    if s is None:
        return default
    try:
        return json.loads(s)
    except (TypeError, ValueError):
        return default
