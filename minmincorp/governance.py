"""Governance: GREEN / YELLOW / RED permission levels, approvals, emergency stop,
spending limits, rate limits and a hash-chained audit log.

Every guarded action calls `Governance.check(...)`. The decision is enforced in code:
callers raise on `deny` and never execute on `needs_approval`.
"""
from __future__ import annotations

import hashlib
import uuid

from .db import DB, dumps, loads, now

GREEN, YELLOW, RED = "GREEN", "YELLOW", "RED"

# Action catalog. Anything not listed is RED by default (fail closed).
ACTION_LEVELS: dict[str, str] = {
    # GREEN: research, analysis, drafts, sandbox dev, tests, training, planning, internal optimisation
    "research": GREEN, "analyze": GREEN, "draft_content": GREEN, "sandbox_build": GREEN,
    "run_tests": GREEN, "train_agent": GREEN, "plan": GREEN, "internal_optimize": GREEN,
    "memory_write": GREEN, "report": GREEN, "health_check": GREEN, "audit_verify": GREEN,
    "read_connector": GREEN, "internal_message": GREEN, "kpi_score": GREEN,
    # YELLOW: routine business inside granted scope and budget, approved by manager + control
    "publish_content": YELLOW, "reply_customer": YELLOW, "ads_change_within_budget": YELLOW,
    "hire_agent": YELLOW, "terminate_agent": YELLOW, "suspend_agent": YELLOW, "promote_agent": YELLOW,
    "transfer_agent": YELLOW, "payroll_post": YELLOW, "mnc_budget_allocate": YELLOW,
    "deploy_internal_app": YELLOW, "apply_improvement": YELLOW, "write_connector": YELLOW,
    "mnc_mint": YELLOW,
    # RED: owner only
    "real_money_transfer": RED, "change_bank_account": RED, "borrow": RED, "sign_contract": RED,
    "spend_over_budget": RED, "grant_admin": RED, "change_security_policy": RED,
    "delete_critical_data": RED, "issue_crypto": RED, "out_of_scope_action": RED,
    "real_spend": RED,
}

# Roles that may approve YELLOW actions (manager + control function)
YELLOW_APPROVERS = {"EXE-CEO", "EXE-COO", "EXE-CFO", "EXE-CHRO", "EXE-CTO", "EXE-CMO", "EXE-CSO", "EXE-COS"}
CONTROL_DEPTS = {"D18", "D19", "D20"}  # legal, security, audit


class Denied(Exception):
    pass


class NeedsApproval(Exception):
    def __init__(self, approval_id: str, level: str):
        super().__init__(f"needs {level} approval: {approval_id}")
        self.approval_id = approval_id
        self.level = level


class Governance:
    def __init__(self, db: DB):
        self.db = db
        if self.db.meta("real_money_budget_vnd") is None:
            # Directive 22: default new real-money budget is 0 until the owner sets one.
            self.db.set_meta("real_money_budget_vnd", "0")
            self.db.set_meta("real_money_spent_vnd", "0")
        if self.db.meta("emergency_stop") is None:
            self.db.set_meta("emergency_stop", "0")

    # ---------- emergency stop ----------
    def stopped(self) -> bool:
        return self.db.meta("emergency_stop") == "1"

    def emergency_stop(self, actor: str, reason: str):
        self.db.set_meta("emergency_stop", "1")
        self.audit(actor, "emergency_stop", None, {"reason": reason}, RED, "executed")

    def resume(self, actor: str):
        if actor != "OWNER":
            self.audit(actor, "resume", None, {}, RED, "denied")
            raise Denied("Only the owner can lift an emergency stop")
        self.db.set_meta("emergency_stop", "0")
        self.audit(actor, "resume", None, {}, RED, "executed")

    # ---------- policy ----------
    @staticmethod
    def level_of(action: str) -> str:
        return ACTION_LEVELS.get(action, RED)

    def check(self, actor: str, action: str, target: str | None = None, detail: dict | None = None,
              approval_id: str | None = None) -> str:
        """Return 'allow'. Raise Denied or NeedsApproval otherwise. Always audited."""
        detail = detail or {}
        level = self.level_of(action)
        if self.stopped() and action not in ("report", "audit_verify", "health_check"):
            self.audit(actor, action, target, detail, level, "denied:emergency_stop")
            raise Denied("Emergency stop is active")
        if actor != "OWNER" and actor != "SYSTEM":
            ag = self.db.one("SELECT status, permissions FROM agents WHERE id=?", (actor,))
            if not ag:
                self.audit(actor, action, target, detail, level, "denied:unknown_actor")
                raise Denied(f"Unknown actor {actor}")
            if ag["status"] not in ("active", "probation"):
                self.audit(actor, action, target, detail, level, "denied:inactive")
                raise Denied(f"Agent {actor} is {ag['status']}")
            perms = set(loads(ag["permissions"], []))
            if action not in perms and "*green" not in perms:
                self.audit(actor, action, target, detail, level, "denied:no_permission")
                raise Denied(f"{actor} lacks permission {action}")
            if "*green" in perms and action not in perms and level != GREEN:
                self.audit(actor, action, target, detail, level, "denied:no_permission")
                raise Denied(f"{actor} lacks permission {action}")
        if level == GREEN or actor == "OWNER":
            self.audit(actor, action, target, detail, level, "allow")
            return "allow"
        if approval_id:
            ap = self.db.one("SELECT * FROM approvals WHERE id=?", (approval_id,))
            if ap and ap["status"] == "approved" and ap["action"] == action:
                self.audit(actor, action, target, detail, level, f"allow:approval:{approval_id}")
                self.db.x("UPDATE approvals SET status='used' WHERE id=?", (approval_id,))
                return "allow"
            self.audit(actor, action, target, detail, level, "denied:bad_approval")
            raise Denied("Approval missing, not approved, or already used")
        ap_id = self.request_approval(actor, action, level, {"target": target, **detail})
        raise NeedsApproval(ap_id, level)

    def request_approval(self, actor: str, action: str, level: str, detail: dict) -> str:
        ap_id = "AP-" + uuid.uuid4().hex[:10]
        self.db.x("INSERT INTO approvals(id,action,level,requested_by,detail,created_at) VALUES(?,?,?,?,?,?)",
                  (ap_id, action, level, actor, dumps(detail), now()))
        self.audit(actor, action, detail.get("target"), detail, level, f"approval_requested:{ap_id}")
        return ap_id

    def decide(self, approval_id: str, approver: str, approve: bool) -> dict:
        ap = self.db.one("SELECT * FROM approvals WHERE id=?", (approval_id,))
        if not ap or ap["status"] != "pending":
            raise Denied("No pending approval")
        if ap["requested_by"] == approver:
            raise Denied("Requester cannot approve own request")
        if ap["level"] == RED and approver != "OWNER":
            raise Denied("RED actions need the owner")
        if ap["level"] == YELLOW and approver != "OWNER":
            ag = self.db.one("SELECT department, status FROM agents WHERE id=?", (approver,))
            if not ag or ag["status"] != "active" or not (approver in YELLOW_APPROVERS or ag["department"] in CONTROL_DEPTS):
                raise Denied("Approver lacks YELLOW authority")
        status = "approved" if approve else "rejected"
        self.db.x("UPDATE approvals SET status=?, decided_by=?, decided_at=? WHERE id=?",
                  (status, approver, now(), approval_id))
        self.audit(approver, "decide_approval", approval_id, {"status": status}, ap["level"], status)
        return {**ap, "status": status, "decided_by": approver}

    def pending(self, level: str | None = None):
        if level:
            return self.db.q("SELECT * FROM approvals WHERE status='pending' AND level=? ORDER BY created_at", (level,))
        return self.db.q("SELECT * FROM approvals WHERE status='pending' ORDER BY created_at")

    # ---------- real money ----------
    def real_budget(self) -> tuple[int, int]:
        return int(self.db.meta("real_money_budget_vnd") or 0), int(self.db.meta("real_money_spent_vnd") or 0)

    def set_real_budget(self, actor: str, vnd: int):
        if actor != "OWNER":
            self.audit(actor, "set_real_budget", None, {"vnd": vnd}, RED, "denied")
            raise Denied("Only the owner sets the real-money budget")
        self.db.set_meta("real_money_budget_vnd", str(int(vnd)))
        self.audit(actor, "set_real_budget", None, {"vnd": vnd}, RED, "executed")

    def authorize_real_spend(self, actor: str, vnd: int, purpose: str, approval_id: str | None = None):
        """Real spend needs RED approval AND must fit inside the owner budget."""
        budget, spent = self.real_budget()
        if spent + vnd > budget:
            self.audit(actor, "real_spend", None, {"vnd": vnd, "purpose": purpose, "budget": budget, "spent": spent},
                       RED, "denied:over_budget")
            raise Denied(f"Over real-money budget ({spent}+{vnd} > {budget} VND)")
        self.check(actor, "real_spend", None, {"vnd": vnd, "purpose": purpose}, approval_id)
        self.db.set_meta("real_money_spent_vnd", str(spent + vnd))

    # ---------- rate limit ----------
    def rate_ok(self, key: str, limit: int, window_s: int = 60) -> bool:
        t = now()
        hits = [h for h in loads(self.db.meta(f"rate:{key}"), []) if t - h < window_s]
        if len(hits) >= limit:
            return False
        hits.append(t)
        self.db.set_meta(f"rate:{key}", dumps(hits))
        return True

    # ---------- audit ----------
    def audit(self, actor, action, target, detail, level, decision):
        with self.db.tx() as c:
            last = c.execute("SELECT hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
            prev = last["hash"] if last else "GENESIS"
            at = now()
            body = dumps([actor, action, target, detail, level, decision, at, prev])
            h = hashlib.sha256(body.encode()).hexdigest()
            c.execute("INSERT INTO audit_log(actor,action,target,detail,level,decision,at,prev_hash,hash) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", (actor, action, target, dumps(detail), level, decision, at, prev, h))

    def verify_audit(self) -> dict:
        prev = "GENESIS"
        n = 0
        for r in self.db.q("SELECT * FROM audit_log ORDER BY seq"):
            body = dumps([r["actor"], r["action"], r["target"], loads(r["detail"]), r["level"], r["decision"],
                          r["at"], prev])
            if r["prev_hash"] != prev or hashlib.sha256(body.encode()).hexdigest() != r["hash"]:
                return {"ok": False, "broken_at": r["seq"], "checked": n}
            prev = r["hash"]
            n += 1
        return {"ok": True, "checked": n}

    # ---------- exceptions (things that need the owner or are blocked) ----------
    def exception(self, kind: str, detail: str, needs_owner: bool = True):
        self.db.x("INSERT OR IGNORE INTO exceptions(kind,detail,needs_owner,at) VALUES(?,?,?,?)",
                  (kind, detail, 1 if needs_owner else 0, now()))

    def open_exceptions(self):
        return self.db.q("SELECT * FROM exceptions WHERE status='open' ORDER BY needs_owner DESC, at")
