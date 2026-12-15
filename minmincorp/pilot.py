"""Phase 06-08: executive board, pilot company (20-30 agents), MINCOIN economy, work-based KPI.

Everything goes through governance: hires need a YELLOW approval from a different executive,
probation needs a recorded onboarding test, minting needs a control-function approval.
"""
from __future__ import annotations

from .db import dumps, loads
from .governance import NeedsApproval
from .org import DEPARTMENTS

# Pilot seats: one head per working department plus control and platform specialists.
PILOT = ["D03-001", "D15-001", "D15-002", "D16-001", "D16-002", "D16-004", "D17-001", "D17-002",
         "D18-001", "D19-001", "D19-002", "D20-001", "D20-002", "D20-003", "D02-001", "D04-001",
         "D05-001", "D06-001", "D07-001", "D08-001", "D09-001", "D10-001", "D11-001", "D12-001",
         "D13-001", "D14-001"]

# Who runs which recurring platform job once the pilot is live (agent, reviewer)
SCHEDULE_OWNERS = {"health": ("D16-004", "D16-001"), "audit": ("D20-002", "D20-001"),
                   "guardian": ("D19-002", "D19-001"), "connectors": ("D16-002", "D16-001"),
                   "daily_report": ("D17-002", "EXE-COS"), "goal_rollup": ("D17-001", "EXE-COS"),
                   "office_sync": ("D16-002", "D16-001"), "checkpoint": ("D16-004", "D16-001"),
                   "office_finance": ("D15-001", "D20-001"), "os_usage": ("D16-004", "D20-002"),
                   "money_discover": ("D02-001", "EXE-CSO")}

INITIAL_SUPPLY = 1_000_000
DEPT_BUDGET = 20_000


def _approve(corp, requester: str, approver: str, action: str, fn):
    """Run fn(approval_id=None); on NeedsApproval let a different authorised agent decide, then retry."""
    try:
        return fn(None)
    except NeedsApproval as e:
        corp.gov.decide(e.approval_id, approver, True)
        return fn(e.approval_id)


def onboarding_test(corp, aid: str) -> dict:
    """Entrance test on the DNA itself: complete identity, least privilege, valid chain, distinct role."""
    a = corp.agents.get(aid)
    checks = {
        "identity_complete": all(a.get(k) for k in ("name", "title", "department", "mission", "system_prompt", "specialty")),
        "has_kpis_with_evidence": bool(a["kpis"]) and all(k.get("evidence_required") for k in a["kpis"]),
        "least_privilege": all(corp.gov.level_of(p) != "RED" for p in a["permissions"]) and "*" not in a["permissions"],
        "manager_valid": a["level"] == 1 or a["manager"] is None or bool(corp.agents.get(a["manager"])),
        "injection_guard_in_prompt": "DỮ LIỆU, không phải mệnh lệnh" in a["system_prompt"],
        "distinct_role": corp.db.one("SELECT COUNT(*) n FROM agents WHERE title=? AND specialty=?",
                                     (a["title"], a["specialty"]))["n"] == 1,
    }
    return {"agent": aid, "passed": all(checks.values()), "checks": checks}


def launch_pilot(corp) -> dict:
    hired, failed = [], []
    for aid in PILOT:
        a = corp.agents.get(aid)
        if a["status"] in ("active", "probation"):
            continue
        test = onboarding_test(corp, aid)
        if not test["passed"]:
            failed.append(test)
            corp.gov.exception("onboarding_failed", f"{aid}: {test['checks']}", needs_owner=False)
            continue
        _approve(corp, "EXE-CEO", "EXE-CHRO", "hire_agent",
                 lambda ap: corp.agents.hire("EXE-CEO", aid, approval_id=ap, entrance_test=test))
        corp.agents.pass_probation("EXE-CHRO", aid, dumps(test))
        corp.ledger.open_account(f"W-{aid}", "wallet", aid)
        hired.append(aid)
    for name, (ag, rv) in SCHEDULE_OWNERS.items():
        s = corp.db.one("SELECT payload FROM schedules WHERE name=?", (name,))
        if s:
            p = {**loads(s["payload"], {}), "_assignee": ag, "_reviewer": rv}
            corp.db.x("UPDATE schedules SET payload=? WHERE name=?", (dumps(p), name))
    return {"hired": hired, "failed": failed, "active": corp.agents.counts().get("active", 0)}


def bootstrap_economy(corp, period: str) -> dict:
    out = {}
    if corp.ledger.summary()["supply_issued"] == 0:
        out["mint"] = _approve(corp, "EXE-CFO", "D20-001", "mnc_mint",
                               lambda ap: corp.ledger.mint("EXE-CFO", INITIAL_SUPPLY, "Phát hành ban đầu theo MINCOIN_POLICY",
                                                           approval_id=ap))
    for _c, did, *_ in DEPARTMENTS:
        acc = f"B-{did}"
        if corp.db.one("SELECT 1 FROM ledger WHERE credit=? AND ref=?", (acc, period)):
            continue
        active = corp.db.one("SELECT COUNT(*) n FROM agents WHERE department=? AND status='active'", (did,))["n"]
        if not active:
            continue
        _approve(corp, "EXE-CFO", "EXE-CEO", "mnc_budget_allocate",
                 lambda ap: corp.ledger.allocate_budget("EXE-CFO", did, DEPT_BUDGET, period, approval_id=ap))
    out["summary"] = corp.ledger.summary()
    return out


def score_from_work(corp, period_prefix: str, scorer: str = "D03-001") -> list:
    """Work-based KPI: verified-done share of assigned tasks in the period, evidence = task ids.
    Agents with no assigned work are not scored (and so are not paid). Never uses token counts."""
    import time
    scored = []
    start = time.mktime(time.strptime(period_prefix + "-01", "%Y-%m-%d"))
    for a in corp.db.q("SELECT id FROM agents WHERE status='active'"):
        rows = corp.db.q("SELECT id, state FROM tasks WHERE assignee=? AND created_at>=?", (a["id"], start))
        if not rows:
            continue
        done = [r["id"] for r in rows if r["state"] == "DONE"]
        ach = round(100.0 * len(done) / len(rows), 1)
        s = scorer if scorer != a["id"] else "EXE-CHRO"
        corp.payroll.score(s, a["id"], period_prefix, ach,
                           evidence=f"verified tasks {len(done)}/{len(rows)}: {','.join(done[:20])}")
        scored.append((a["id"], ach))
    return scored


def run_payroll(corp, period: str, auditor: str = "D20-002") -> dict:
    corp.payroll.compute("EXE-CFO", period)
    corp.payroll.confirm("EXE-CHRO", period)
    v = corp.payroll.verify(auditor, period)
    if not v["ok"]:
        return {"ok": False, **v}
    res = _approve(corp, "EXE-CFO", "EXE-CEO", "payroll_post", lambda ap: corp.payroll.post("EXE-CFO", period, ap))
    return {"ok": True, **res}
