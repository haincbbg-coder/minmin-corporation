"""AI meeting room. A meeting exists only for a goal or task, has an agenda, a participant list,
a hard turn limit and an MNC budget, and must end with a conclusion plus owned action items
(which become real tasks). Agents cannot talk in loops: the turn cap is enforced in code."""
from __future__ import annotations

import uuid

from .db import DB, dumps, loads, now
from .governance import Governance

MEETING_COST_MNC = 50  # charged to the chair's department budget when the meeting closes


class Meetings:
    def __init__(self, db: DB, gov: Governance, goals, ledger):
        self.db = db
        self.gov = gov
        self.goals = goals
        self.ledger = ledger
        self.db.x("CREATE TABLE IF NOT EXISTS meetings (id TEXT PRIMARY KEY, goal TEXT, task TEXT, chair TEXT NOT NULL, "
                  "agenda TEXT NOT NULL, participants TEXT NOT NULL, max_turns INTEGER NOT NULL, turns INTEGER NOT NULL "
                  "DEFAULT 0, status TEXT NOT NULL, conclusion TEXT, actions TEXT, created_at REAL NOT NULL, closed_at REAL)")

    def open(self, chair: str, agenda: list[str], participants: list[str], goal: str | None = None,
             task: str | None = None, max_turns: int = 12) -> str:
        if not (goal or task):
            raise ValueError("a meeting must serve a goal or a task")
        if not agenda:
            raise ValueError("agenda required")
        if not 2 <= max_turns <= 40:
            raise ValueError("max_turns must be 2..40")
        people = sorted(set(participants) | {chair})
        for p in people:
            a = self.db.one("SELECT status FROM agents WHERE id=?", (p,))
            if not a or a["status"] != "active":
                raise ValueError(f"{p} is not an active agent")
        self.gov.check(chair, "internal_message", "meeting", {"agenda": agenda})
        mid = "M-" + uuid.uuid4().hex[:8]
        self.db.x("INSERT INTO meetings(id,goal,task,chair,agenda,participants,max_turns,status,created_at) "
                  "VALUES(?,?,?,?,?,?,?,?,?)", (mid, goal, task, chair, dumps(agenda), dumps(people), max_turns, "open", now()))
        return mid

    def say(self, mid: str, agent: str, kind: str, body: str) -> int:
        m = self.get(mid)
        if m["status"] != "open":
            raise ValueError("meeting closed")
        if agent not in m["participants"]:
            raise PermissionError("not a participant")
        if kind not in ("proposal", "objection", "data", "question", "answer"):
            raise ValueError("bad contribution kind")
        if m["turns"] >= m["max_turns"]:
            raise ValueError("turn limit reached: the chair must conclude")
        self.db.x("INSERT INTO messages(sender,recipient,kind,task,goal,body,at) VALUES(?,?,?,?,?,?,?)",
                  (agent, mid, f"meeting:{kind}", m["task"], m["goal"], body, now()))
        self.db.x("UPDATE meetings SET turns=turns+1 WHERE id=?", (mid,))
        return m["turns"] + 1

    def close(self, mid: str, chair: str, conclusion: str, actions: list[dict]) -> dict:
        m = self.get(mid)
        if chair != m["chair"]:
            raise PermissionError("only the chair concludes")
        if not conclusion or not actions:
            raise ValueError("conclusion and at least one owned action required")
        made = []
        for a in actions:
            if a["owner"] not in m["participants"]:
                raise ValueError(f"action owner {a['owner']} did not attend")
            reviewer = a.get("reviewer") or (chair if chair != a["owner"] else next(p for p in m["participants"] if p != chair))
            made.append(self.goals.add_task(a["title"], a.get("kind", "os_delegate"), goal=m["goal"],
                                            payload={"prompt": a.get("prompt", a["title"]), "meeting": mid},
                                            assignee=a["owner"], reviewer=reviewer,
                                            executor=a.get("executor", "minmin_os"), acceptance=a.get("acceptance", "")))
        dept = self.db.one("SELECT department FROM agents WHERE id=?", (chair,))["department"]
        budget = f"B-{dept}"
        if self.ledger.balance(budget) >= MEETING_COST_MNC:
            self.ledger.spend_resource(chair, budget, MEETING_COST_MNC, f"Họp {mid}", mid)
        self.db.x("UPDATE meetings SET status='closed', conclusion=?, actions=?, closed_at=? WHERE id=?",
                  (conclusion, dumps(made), now(), mid))
        self.gov.audit(chair, "meeting_close", mid, {"actions": made}, "GREEN", "executed")
        return {"meeting": mid, "tasks": made}

    def get(self, mid):
        m = self.db.one("SELECT * FROM meetings WHERE id=?", (mid,))
        if not m:
            raise KeyError(mid)
        m["agenda"] = loads(m["agenda"], [])
        m["participants"] = loads(m["participants"], [])
        m["actions"] = loads(m["actions"], [])
        m["minutes"] = self.db.q("SELECT sender, kind, body, at FROM messages WHERE recipient=? ORDER BY id", (mid,))
        return m

    def all(self):
        return self.db.q("SELECT id, goal, task, chair, status, turns, max_turns, conclusion, created_at FROM meetings "
                         "ORDER BY created_at DESC LIMIT 100")
