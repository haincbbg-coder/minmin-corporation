"""AI payroll (separate from human payroll in MinMin Office).

Income = base salary x KPI coefficient + value bonus + initiative bonus.
CFO computes, CHRO confirms performance, Audit verifies independently; only then it posts.
KPI scores must carry evidence. Token use / chat count are never rewarded.
"""
from __future__ import annotations

import uuid

from .db import DB, dumps, loads, now
from .governance import Governance
from .ledger import Ledger, TREASURY

FORBIDDEN_EVIDENCE = ("token", "số cuộc trò chuyện", "message_count", "chat_count")


def kpi_coefficient(achievement_pct: float) -> float:
    a = achievement_pct
    if a < 50:
        return 0.3
    if a < 70:
        return 0.6
    if a < 90:
        return 0.8
    if a <= 100:
        return 1.0
    if a <= 120:
        return 1.2
    return 1.5


class Payroll:
    def __init__(self, db: DB, gov: Governance, ledger: Ledger):
        self.db = db
        self.gov = gov
        self.ledger = ledger

    def score(self, scorer: str, agent: str, period: str, achievement: float, evidence: str,
              value_bonus: int = 0, initiative_bonus: int = 0):
        if scorer == agent:
            raise PermissionError("agents cannot score themselves")
        if not evidence or any(w in evidence.lower() for w in FORBIDDEN_EVIDENCE):
            raise ValueError("KPI needs outcome evidence (not token/chat volume)")
        if not 0 <= achievement <= 300:
            raise ValueError("achievement out of range")
        self.gov.check(scorer, "kpi_score", agent, {"period": period, "achievement": achievement})
        self.db.x("INSERT INTO kpi_scores(agent,period,achievement,value_bonus,initiative_bonus,evidence,scored_by) "
                  "VALUES(?,?,?,?,?,?,?) ON CONFLICT(agent,period) DO UPDATE SET achievement=excluded.achievement, "
                  "value_bonus=excluded.value_bonus, initiative_bonus=excluded.initiative_bonus, evidence=excluded.evidence, "
                  "scored_by=excluded.scored_by", (agent, period, achievement, value_bonus, initiative_bonus, evidence, scorer))

    def compute(self, cfo: str, period: str) -> dict:
        if cfo != "EXE-CFO":
            raise PermissionError("AI CFO computes payroll")
        self.gov.check(cfo, "kpi_score", f"payroll:{period}", {})
        if self.db.one("SELECT 1 FROM payroll_runs WHERE period=? AND status!='draft'", (period,)):
            raise ValueError("payroll already confirmed for period")
        lines = []
        for a in self.db.q("SELECT id, base_salary FROM agents WHERE status IN ('active','probation') ORDER BY id"):
            s = self.db.one("SELECT * FROM kpi_scores WHERE agent=? AND period=?", (a["id"], period))
            if not s:
                lines.append({"agent": a["id"], "base": a["base_salary"], "achievement": None, "coef": 0,
                              "value_bonus": 0, "initiative_bonus": 0, "pay": 0, "note": "chưa có KPI có bằng chứng"})
                continue
            coef = kpi_coefficient(s["achievement"])
            pay = int(round(a["base_salary"] * coef)) + s["value_bonus"] + s["initiative_bonus"]
            lines.append({"agent": a["id"], "base": a["base_salary"], "achievement": s["achievement"], "coef": coef,
                          "value_bonus": s["value_bonus"], "initiative_bonus": s["initiative_bonus"], "pay": pay,
                          "evidence": s["evidence"]})
        total = sum(l["pay"] for l in lines)
        rid = "PR-" + period
        self.db.x("INSERT INTO payroll_runs(id,period,status,lines,total,computed_by,created_at) VALUES(?,?,?,?,?,?,?) "
                  "ON CONFLICT(period) DO UPDATE SET lines=excluded.lines,total=excluded.total,status='computed',"
                  "computed_by=excluded.computed_by", (rid, period, "computed", dumps(lines), total, cfo, now()))
        self.db.x("UPDATE payroll_runs SET status='computed' WHERE id=?", (rid,))
        return {"id": rid, "total": total, "lines": lines}

    def confirm(self, chro: str, period: str):
        if chro != "EXE-CHRO":
            raise PermissionError("AI CHRO confirms performance")
        r = self._run(period, "computed")
        self.db.x("UPDATE payroll_runs SET status='confirmed', confirmed_by=? WHERE id=?", (chro, r["id"]))

    def verify(self, auditor: str, period: str) -> dict:
        ag = self.db.one("SELECT department, status FROM agents WHERE id=?", (auditor,))
        if not ag or ag["department"] != "D20" or ag["status"] != "active":
            raise PermissionError("independent audit (D20) verifies payroll")
        r = self._run(period, "confirmed")
        issues = []
        for l in loads(r["lines"], []):
            s = self.db.one("SELECT * FROM kpi_scores WHERE agent=? AND period=?", (l["agent"], period))
            if s:
                exp = int(round(l["base"] * kpi_coefficient(s["achievement"]))) + s["value_bonus"] + s["initiative_bonus"]
                if exp != l["pay"]:
                    issues.append(f"{l['agent']}: {l['pay']} != {exp}")
                if s["scored_by"] == l["agent"]:
                    issues.append(f"{l['agent']}: self-scored")
            elif l["pay"]:
                issues.append(f"{l['agent']}: paid without KPI")
        if issues:
            self.gov.exception("payroll_audit_failed", f"{period}: {issues[:5]}", needs_owner=False)
            return {"ok": False, "issues": issues}
        self.db.x("UPDATE payroll_runs SET status='verified', verified_by=? WHERE id=?", (auditor, r["id"]))
        return {"ok": True}

    def post(self, actor: str, period: str, approval_id: str | None = None) -> dict:
        r = self._run(period, "verified")
        self.gov.check(actor, "payroll_post", f"payroll:{period}", {"total": r["total"]}, approval_id)
        if self.ledger.balance(TREASURY) < r["total"]:
            raise ValueError("treasury cannot cover payroll")
        txs = []
        for l in loads(r["lines"], []):
            if l["pay"] > 0:
                w = f"W-{l['agent']}"
                self.ledger.open_account(w, "wallet", l["agent"])
                txs.append(self.ledger.pay(actor, TREASURY, w, l["pay"], "salary", f"Lương {period}", r["id"]))
                self.db.x("INSERT INTO agent_history(agent,kind,detail,ref,at) VALUES(?,?,?,?,?)",
                          (l["agent"], "income", f"Lương {period}: {l['pay']} MNC (KPI {l['achievement']}%)", r["id"], now()))
        self.db.x("UPDATE payroll_runs SET status='posted', posted_at=? WHERE id=?", (now(), r["id"]))
        return {"posted": len(txs), "total": r["total"]}

    def _run(self, period, need):
        r = self.db.one("SELECT * FROM payroll_runs WHERE period=?", (period,))
        if not r or r["status"] != need:
            raise ValueError(f"payroll {period} must be '{need}' (is {r['status'] if r else 'missing'})")
        return r
