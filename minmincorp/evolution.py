"""Self-evolution (controlled) and Software Factory app registry.

DETECT -> PROPOSE -> EXPERIMENT -> TEST -> REVIEW -> DEPLOY -> MEASURE -> LEARN.
An improvement deploys only when the measured candidate beats the baseline by `min_gain`
on its stated metric, an independent reviewer signs off, and the previous value is kept
for rollback. Protected targets (security, audit, financial limits, the master goal) cannot
be changed by this engine at all.
"""
from __future__ import annotations

import uuid

from .db import DB, dumps, loads, now
from .governance import Governance

PROTECTED_PREFIXES = ("governance.", "security.", "audit.", "ledger.", "master_goal", "approval.", "real_money")


class Evolution:
    def __init__(self, db: DB, gov: Governance):
        self.db = db
        self.gov = gov

    def propose(self, agent: str, target: str, hypothesis: str, metric: str, candidate_value,
                higher_is_better: bool = True, min_gain: float = 0.02) -> str:
        if target.startswith(PROTECTED_PREFIXES):
            self.gov.audit(agent, "propose_improvement", target, {}, "RED", "denied:protected")
            raise PermissionError("protected target: owner-only change")
        if not hypothesis or not metric:
            raise ValueError("needs hypothesis and metric")
        iid = "IMP-" + uuid.uuid4().hex[:8]
        self.db.x("INSERT INTO improvements(id,target,hypothesis,metric,higher_is_better,min_gain,status,proposed_by,"
                  "applied,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (iid, target, hypothesis, metric, 1 if higher_is_better else 0, min_gain, "PROPOSED", agent,
                   dumps(candidate_value), now(), now()))
        return iid

    def record_experiment(self, iid: str, baseline: float, candidate: float):
        self.db.x("UPDATE improvements SET baseline=?, candidate=?, status='TESTED', updated_at=? WHERE id=?",
                  (baseline, candidate, now(), iid))

    def review(self, reviewer: str, iid: str) -> dict:
        imp = self.db.one("SELECT * FROM improvements WHERE id=?", (iid,))
        if imp["proposed_by"] == reviewer:
            raise PermissionError("independent reviewer required")
        if imp["status"] != "TESTED":
            raise ValueError("needs experiment results first")
        b, c = imp["baseline"], imp["candidate"]
        gain = (c - b) / abs(b) if b else (1.0 if c > b else 0.0)
        if not imp["higher_is_better"]:
            gain = -gain
        ok = gain >= imp["min_gain"]
        self.db.x("UPDATE improvements SET status=?, reviewed_by=?, updated_at=? WHERE id=?",
                  ("APPROVED" if ok else "REJECTED", reviewer, now(), iid))
        return {"approved": ok, "gain": round(gain, 4)}

    def deploy(self, actor: str, iid: str, config: dict, approval_id: str | None = None) -> dict:
        imp = self.db.one("SELECT * FROM improvements WHERE id=?", (iid,))
        if imp["status"] != "APPROVED":
            raise ValueError("only approved improvements deploy")
        self.gov.check(actor, "apply_improvement", imp["target"], {"id": iid}, approval_id)
        prev = config.get(imp["target"])
        config[imp["target"]] = loads(imp["applied"])
        self.db.x("UPDATE improvements SET status='DEPLOYED', previous=?, updated_at=? WHERE id=?", (dumps(prev), now(), iid))
        self.db.set_meta(f"config:{imp['target']}", dumps(config[imp["target"]]))
        return config

    def rollback(self, actor: str, iid: str, config: dict) -> dict:
        imp = self.db.one("SELECT * FROM improvements WHERE id=?", (iid,))
        if imp["status"] != "DEPLOYED":
            raise ValueError("not deployed")
        config[imp["target"]] = loads(imp["previous"])
        self.db.set_meta(f"config:{imp['target']}", imp["previous"])
        self.db.x("UPDATE improvements SET status='ROLLED_BACK', updated_at=? WHERE id=?", (now(), iid))
        self.gov.audit(actor, "rollback_improvement", iid, {}, "YELLOW", "executed")
        return config


class AppRegistry:
    """Internal App Registry: nothing is 'released' without recorded passing tests."""

    def __init__(self, db: DB, gov: Governance):
        self.db = db
        self.gov = gov

    def register(self, owner: str, app_id: str, name: str, purpose: str, repo: str | None, version: str):
        self.db.x("INSERT INTO apps(id,name,purpose,repo,version,status,owner,created_at) VALUES(?,?,?,?,?,?,?,?) "
                  "ON CONFLICT(id) DO UPDATE SET version=excluded.version, purpose=excluded.purpose",
                  (app_id, name, purpose, repo, version, "development", owner, now()))

    def record_tests(self, app_id: str, passed: int, failed: int):
        self.db.x("UPDATE apps SET tests_passed=?, status=? WHERE id=?",
                  (passed, "tested" if failed == 0 and passed > 0 else "failing", app_id))

    def release(self, actor: str, app_id: str, approval_id=None):
        a = self.db.one("SELECT * FROM apps WHERE id=?", (app_id,))
        if a["status"] != "tested":
            raise ValueError("cannot release untested app")
        self.gov.check(actor, "deploy_internal_app", app_id, {"version": a["version"]}, approval_id)
        self.db.x("UPDATE apps SET status='released' WHERE id=?", (app_id,))

    def all(self):
        return self.db.q("SELECT * FROM apps ORDER BY created_at")
