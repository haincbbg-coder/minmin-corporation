"""Goal tree and task queue with the mandated state machine.

PENDING -> READY -> RUNNING -> REVIEW -> VERIFIED -> DONE, plus BLOCKED, FAILED, RETRY, CANCELLED.
The reviewer of a task must differ from its assignee (independent check).
"""
from __future__ import annotations

import uuid

from .db import DB, dumps, loads, now

STATES = ["PENDING", "READY", "RUNNING", "REVIEW", "VERIFIED", "DONE", "BLOCKED", "FAILED", "RETRY", "CANCELLED"]
ALLOWED = {
    "PENDING": {"READY", "BLOCKED", "CANCELLED"},
    "READY": {"RUNNING", "BLOCKED", "CANCELLED"},
    "RUNNING": {"REVIEW", "FAILED", "RETRY", "BLOCKED", "DONE", "CANCELLED"},
    "REVIEW": {"VERIFIED", "RETRY", "FAILED", "CANCELLED"},
    "VERIFIED": {"DONE"},
    "RETRY": {"READY", "FAILED", "CANCELLED"},
    "BLOCKED": {"READY", "PENDING", "CANCELLED"},
    "FAILED": {"RETRY", "CANCELLED"},
    "DONE": set(),
    "CANCELLED": set(),
}
TERMINAL = {"DONE", "CANCELLED"}


class TransitionError(Exception):
    pass


class Goals:
    def __init__(self, db: DB):
        self.db = db

    # ---------- goals ----------
    def create(self, objective: str, owner: str, expected_outcome: str, success_criteria: list[str],
               parent: str | None = None, deadline: str | None = None, budget_mnc: int = 0, budget_vnd: int = 0,
               risk_limit: str = "", dependencies: list[str] | None = None, stop_conditions: list[str] | None = None,
               gid: str | None = None) -> str:
        if not success_criteria:
            raise ValueError("goal needs success criteria")
        gid = gid or "G-" + uuid.uuid4().hex[:8]
        t = now()
        self.db.x("INSERT INTO goals(id,parent,objective,owner,expected_outcome,deadline,budget_mnc,budget_vnd,risk_limit,"
                  "dependencies,success_criteria,stop_conditions,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                  "ON CONFLICT(id) DO NOTHING",
                  (gid, parent, objective, owner, expected_outcome, deadline, budget_mnc, budget_vnd, risk_limit,
                   dumps(dependencies or []), dumps(success_criteria), dumps(stop_conditions or []), t, t))
        return gid

    def get(self, gid):
        g = self.db.one("SELECT * FROM goals WHERE id=?", (gid,))
        if g:
            for k in ("dependencies", "success_criteria", "evidence", "stop_conditions"):
                g[k] = loads(g[k], [])
        return g

    def add_evidence(self, gid: str, evidence: str):
        g = self.get(gid)
        ev = g["evidence"] + [{"at": now(), "evidence": evidence}]
        self.db.x("UPDATE goals SET evidence=?, updated_at=? WHERE id=?", (dumps(ev), now(), gid))

    def rollup(self, gid: str) -> float:
        """Progress = share of DONE tasks in this goal and its subtree (children weighted equally)."""
        kids = [r["id"] for r in self.db.q("SELECT id FROM goals WHERE parent=?", (gid,))]
        tasks = self.db.q("SELECT state FROM tasks WHERE goal=? AND state!='CANCELLED'", (gid,))
        parts = [self.rollup(k) for k in kids]
        if tasks:
            parts.append(sum(1 for t in tasks if t["state"] == "DONE") / len(tasks))
        p = round(sum(parts) / len(parts), 4) if parts else self.get(gid)["progress"]
        self.db.x("UPDATE goals SET progress=?, updated_at=? WHERE id=?", (p, now(), gid))
        return p

    def tree(self, root: str | None = None):
        rows = self.db.q("SELECT id,parent,objective,owner,progress,status,deadline FROM goals ORDER BY created_at")
        by = {}
        for r in rows:
            r["children"] = []
            by[r["id"]] = r
        roots = []
        for r in rows:
            (by[r["parent"]]["children"] if r["parent"] in by else roots).append(r)
        return [by[root]] if root else roots

    # ---------- tasks ----------
    def add_task(self, title: str, kind: str, goal: str | None = None, payload: dict | None = None,
                 assignee: str | None = None, reviewer: str | None = None, executor: str = "local",
                 priority: int = 5, deps: list[str] | None = None, max_attempts: int = 3, acceptance: str = "",
                 tid: str | None = None, needs_review: bool = True) -> str:
        if assignee and reviewer and assignee == reviewer:
            raise ValueError("reviewer must differ from assignee")
        tid = tid or "T-" + uuid.uuid4().hex[:10]
        t = now()
        p = dict(payload or {})
        p.setdefault("_needs_review", needs_review)
        self.db.x("INSERT INTO tasks(id,goal,title,kind,payload,assignee,reviewer,executor,state,priority,deps,max_attempts,"
                  "acceptance,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",
                  (tid, goal, title, kind, dumps(p), assignee, reviewer, executor, "PENDING", priority,
                   dumps(deps or []), max_attempts, acceptance, t, t))
        self.db.x("INSERT INTO task_events(task,from_state,to_state,actor,note,at) VALUES(?,?,?,?,?,?)",
                  (tid, None, "PENDING", "SYSTEM", "created", t))
        return tid

    def task(self, tid):
        r = self.db.one("SELECT * FROM tasks WHERE id=?", (tid,))
        if r:
            r["payload"] = loads(r["payload"], {})
            r["deps"] = loads(r["deps"], [])
            r["result"] = loads(r["result"], r["result"])
        return r

    def move(self, tid: str, to: str, actor: str, note: str = "", **fields):
        with self.db.tx() as c:
            cur = c.execute("SELECT state FROM tasks WHERE id=?", (tid,)).fetchone()
            if not cur:
                raise KeyError(tid)
            frm = cur["state"]
            if to not in ALLOWED[frm]:
                raise TransitionError(f"{tid}: {frm} -> {to} not allowed")
            sets = ["state=?", "updated_at=?"]
            vals = [to, now()]
            for k, v in fields.items():
                sets.append(f"{k}=?")
                vals.append(dumps(v) if k == "result" and not isinstance(v, str) else v)
            c.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id=?", (*vals, tid))
            c.execute("INSERT INTO task_events(task,from_state,to_state,actor,note,at) VALUES(?,?,?,?,?,?)",
                      (tid, frm, to, actor, note[:2000], now()))

    def promote_ready(self) -> int:
        """PENDING/BLOCKED(deps) -> READY when all dependencies are DONE."""
        n = 0
        for t in self.db.q("SELECT id, deps, state, payload FROM tasks WHERE state IN ('PENDING','BLOCKED')"):
            p = loads(t["payload"], {})
            if t["state"] == "BLOCKED" and p.get("_blocked_reason") != "deps":
                continue
            deps = loads(t["deps"], [])
            states = [self.db.one("SELECT state FROM tasks WHERE id=?", (d,)) for d in deps]
            if any(s is None or s["state"] in ("FAILED", "CANCELLED") for s in states):
                if t["state"] != "BLOCKED":
                    p["_blocked_reason"] = "dep_failed"
                    self.move(t["id"], "BLOCKED", "SYSTEM", "dependency failed", payload=dumps(p))
                continue
            if all(s["state"] == "DONE" for s in states):
                self.move(t["id"], "READY", "SYSTEM", "deps satisfied")
                n += 1
            elif t["state"] == "PENDING" and deps:
                p["_blocked_reason"] = "deps"
                self.move(t["id"], "BLOCKED", "SYSTEM", "waiting on deps", payload=dumps(p))
        return n

    def claim(self, lease_s: int = 300) -> dict | None:
        """Atomically claim the highest-priority READY task whose not_before has passed."""
        with self.db.tx() as c:
            r = c.execute("SELECT id FROM tasks WHERE state='READY' AND (not_before IS NULL OR not_before<=?) "
                          "ORDER BY priority ASC, created_at ASC LIMIT 1", (now(),)).fetchone()
            if not r:
                return None
            c.execute("UPDATE tasks SET state='RUNNING', attempts=attempts+1, lease_until=?, updated_at=? WHERE id=?",
                      (now() + lease_s, now(), r["id"]))
            c.execute("INSERT INTO task_events(task,from_state,to_state,actor,note,at) VALUES(?,?,?,?,?,?)",
                      (r["id"], "READY", "RUNNING", "SCHEDULER", "claimed", now()))
        return self.task(r["id"])

    def counts(self):
        return {r["state"]: r["n"] for r in self.db.q("SELECT state, COUNT(*) n FROM tasks GROUP BY state")}

    def events(self, tid):
        return self.db.q("SELECT * FROM task_events WHERE task=? ORDER BY id", (tid,))
