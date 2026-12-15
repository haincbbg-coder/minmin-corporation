import json
import sqlite3
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from minmincorp import org, pilot
from minmincorp.governance import Denied, NeedsApproval
from minmincorp.goals import TransitionError
from minmincorp.ledger import LedgerError
from minmincorp.payroll import kpi_coefficient
from minmincorp.runtime import Corporation


@pytest.fixture
def corp(tmp_path, monkeypatch):
    for k in ("MMC_OS_URL", "MMC_OS_HUB_TOKEN", "MMC_OFFICE_URL", "MMC_OFFICE_TOKEN", "MMC_OS_BRAIN_DIR"):
        monkeypatch.delenv(k, raising=False)
    c = Corporation(tmp_path / "state")
    c.init()
    return c


@pytest.fixture
def live(corp):
    pilot.launch_pilot(corp)
    pilot.bootstrap_economy(corp, "2026-12")
    return corp


# ---------- organisation: 500 distinct agents with full DNA (criteria 5, 6) ----------
def test_500_distinct_agent_profiles(corp):
    rows = corp.db.q("SELECT * FROM agents")
    assert len(rows) == 500 == org.TOTAL_SEATS
    by_dept = {d[1]: d[4] for d in org.DEPARTMENTS}
    for did, n in by_dept.items():
        assert sum(1 for r in rows if r["department"] == did) == n
    assert len({(r["title"], r["specialty"]) for r in rows}) == 500, "no duplicate role just to reach a count"
    dna = corp.agents.dna("D06-002")
    for k in ("id", "name", "title", "department", "level", "manager", "subordinates", "mission", "responsibilities",
              "goal_long", "goal_short", "specialty", "system_prompt", "skills", "tools", "model_tier", "permissions",
              "wallet", "base_salary", "kpis", "history", "version", "status", "activity", "operating_cost_mnc",
              "second_brain"):
        assert k in dna
    assert corp.agents.get("D20-001")["manager"] is None, "audit reports to the owner, not to the CEO"
    assert all("*" not in json.loads(r["permissions"]) for r in rows)


def test_only_executives_start_active(corp):
    assert corp.agents.counts() == {"active": 8, "dormant": 492}


# ---------- governance (criteria 20, 21, 23) ----------
def test_red_needs_owner_and_real_budget_zero(live):
    g = live.gov
    assert g.real_budget() == (0, 0)
    with pytest.raises(Denied):
        g.authorize_real_spend("EXE-CFO", 1000, "ads")
    with pytest.raises(Denied):  # agents do not even hold RED permissions
        g.check("EXE-CEO", "real_money_transfer")
    with pytest.raises(Denied):
        g.set_real_budget("EXE-CFO", 10**6)


def test_yellow_needs_other_agent_approval(live):
    with pytest.raises(NeedsApproval) as e:
        live.gov.check("EXE-CEO", "hire_agent", "D06-002")
    with pytest.raises(Denied):
        live.gov.decide(e.value.approval_id, "EXE-CEO", True)  # requester cannot approve own request
    with pytest.raises(Denied):
        live.gov.decide(e.value.approval_id, "D06-001", True)  # sales head has no YELLOW authority
    live.gov.decide(e.value.approval_id, "EXE-CHRO", True)
    assert live.gov.check("EXE-CEO", "hire_agent", "D06-002", approval_id=e.value.approval_id) == "allow"
    with pytest.raises(Denied):  # approvals are single use
        live.gov.check("EXE-CEO", "hire_agent", "D06-002", approval_id=e.value.approval_id)


def test_unknown_action_fails_closed(live):
    assert live.gov.level_of("whatever_new_thing") == "RED"


def test_emergency_stop_blocks_everything_until_owner(live):
    live.gov.emergency_stop("D19-001", "incident")
    assert live.tick() == {"stopped": True}
    with pytest.raises(Denied):
        live.gov.check("EXE-CEO", "research")
    with pytest.raises(Denied):
        live.gov.resume("EXE-CEO")
    live.gov.resume("OWNER")
    assert live.gov.check("EXE-CEO", "research") == "allow"


def test_audit_chain_detects_tampering(live):
    assert live.gov.verify_audit()["ok"]
    live.db.x("UPDATE audit_log SET decision='allow' WHERE seq=3")
    assert not live.gov.verify_audit()["ok"]


def test_inactive_agent_cannot_act(corp):
    with pytest.raises(Denied):
        corp.gov.check("D06-005", "research")  # dormant seat


# ---------- MINCOIN (criterion 12) ----------
def test_ledger_integrity_and_rules(live):
    v = live.ledger.verify()
    assert v["ok"] and v["supply"] == pilot.INITIAL_SUPPLY
    with pytest.raises(LedgerError):
        live.ledger.pay("EXE-CFO", "W-D06-001", "W-D15-001", 10, "reward", "x", "r")  # empty wallet
    with pytest.raises(LedgerError):
        live.ledger.pay("EXE-CFO", "TREASURY", "W-D06-001", -5, "reward", "x", "r")
    with pytest.raises(NeedsApproval):  # agents cannot mint on their own
        live.ledger.mint("EXE-CFO", 10, "more")
    live.db.x("UPDATE accounts SET balance=balance+999 WHERE id='W-D06-001'")  # direct edit
    assert live.ledger.verify() == {"ok": False, "reason": "balance_mismatch", "account": "W-D06-001"}


def test_ledger_signature_tamper(live):
    live.db.x("UPDATE ledger SET amount=amount+1 WHERE seq=1")
    assert not live.ledger.verify()["ok"]


# ---------- payroll (criteria 11, 13) ----------
@pytest.mark.parametrize("pct,coef", [(10, .3), (49.9, .3), (50, .6), (69, .6), (70, .8), (89, .8), (90, 1.0),
                                      (100, 1.0), (101, 1.2), (120, 1.2), (121, 1.5)])
def test_kpi_coefficient_table(pct, coef):
    assert kpi_coefficient(pct) == coef


def test_payroll_separation_of_duties(live):
    p = live.payroll
    with pytest.raises(PermissionError):
        p.score("D06-001", "D06-001", "2026-12", 100, "self")
    with pytest.raises(ValueError):
        p.score("D03-001", "D06-001", "2026-12", 100, "used 2M token")
    p.score("D03-001", "D06-001", "2026-12", 110, "verified tasks 11/10", value_bonus=50)
    with pytest.raises(PermissionError):
        p.compute("EXE-CEO", "2026-12")
    r = p.compute("EXE-CFO", "2026-12")
    line = next(l for l in r["lines"] if l["agent"] == "D06-001")
    assert line["pay"] == int(3000 * 1.2) + 50
    assert next(l for l in r["lines"] if l["agent"] == "EXE-CEO")["pay"] == 0, "no KPI evidence -> no pay"
    with pytest.raises(PermissionError):
        p.verify("D06-001", "2026-12")
    with pytest.raises(ValueError):  # must be confirmed by CHRO first
        p.verify("D20-002", "2026-12")
    p.confirm("EXE-CHRO", "2026-12")
    assert p.verify("D20-002", "2026-12")["ok"]
    out = pilot._approve(live, "EXE-CFO", "EXE-CEO", "payroll_post", lambda ap: p.post("EXE-CFO", "2026-12", ap))
    assert out["total"] == 3650 and live.ledger.balance("W-D06-001") == 3650
    assert live.ledger.verify()["ok"]


def test_payroll_audit_catches_tampered_line(live):
    live.payroll.score("D03-001", "D06-001", "2026-11", 95, "verified tasks 19/20")
    live.payroll.compute("EXE-CFO", "2026-11")
    live.payroll.confirm("EXE-CHRO", "2026-11")
    row = live.db.one("SELECT lines FROM payroll_runs WHERE period='2026-11'")
    lines = json.loads(row["lines"])
    for l in lines:
        if l["agent"] == "D06-001":
            l["pay"] = 99999
    live.db.x("UPDATE payroll_runs SET lines=? WHERE period='2026-11'", (json.dumps(lines),))
    assert not live.payroll.verify("D20-002", "2026-11")["ok"]


# ---------- HR lifecycle (criterion 14) ----------
def test_hire_probation_terminate_with_handover(live):
    c = live
    pilot._approve(c, "EXE-CEO", "EXE-CHRO", "hire_agent", lambda ap: c.agents.hire("EXE-CEO", "D06-002", ap, {"t": 1}))
    assert c.agents.get("D06-002")["status"] == "probation"
    with pytest.raises(PermissionError):
        c.agents.pass_probation("D06-002", "D06-002", "self")
    c.agents.pass_probation("EXE-CHRO", "D06-002", "onboarding ok")
    c.memory.write("D06-002", 1, "D06-002", "lesson", "Ảnh flatlay ra đơn tốt hơn ảnh mẫu cho đồ ngủ", "test:A/B#1", 0.8)
    mid = c.db.one("SELECT id FROM memories WHERE scope='D06-002'")["id"]
    c.memory.verify("D20-003", mid, "A/B #1 p<0.05")
    tid = c.goals.add_task("viết 5 bài", "noop", assignee="D06-002", reviewer="D06-001")
    pilot._approve(c, "EXE-CEO", "EXE-CHRO", "hire_agent", lambda ap: c.agents.hire("EXE-CEO", "D06-003", ap, {"t": 1}))
    c.agents.pass_probation("EXE-CHRO", "D06-003", "ok")
    with pytest.raises(ValueError):
        c.agents.terminate("EXE-CEO", "D06-002", "kpi thấp", "D06-003")  # no evidence
    res = pilot._approve(c, "EXE-CEO", "EXE-CHRO", "terminate_agent",
                         lambda ap: c.agents.terminate("EXE-CEO", "D06-002", "KPI < 50% 3 kỳ", "D06-003", ap,
                                                       evidence="kpi 2026-10..12"))
    assert res == {"tasks_moved": 1, "knowledge_inherited": 1}
    a = c.agents.get("D06-002")
    assert a["status"] == "terminated" and a["permissions"] == []
    assert c.goals.task(tid)["assignee"] == "D06-003"
    assert c.db.one("SELECT COUNT(*) n FROM agent_history WHERE agent='D06-002'")["n"] >= 3, "history kept"


# ---------- memory / second brain (criteria 6, 7) ----------
def test_memory_acl_provenance_and_verification(live, tmp_path):
    m = live.memory
    mid = m.write("D06-001", 1, "D06-001", "fact", "Khách công sở mua nhiều lúc 20-22h", "pancake:report:2026-12-01", 0.7)
    with pytest.raises(PermissionError):
        m.read("D07-001", 1, "D06-001")  # other agent's private memory
    with pytest.raises(ValueError):
        m.write("D06-001", 1, "D06-001", "fact", "x", "")  # needs a source
    with pytest.raises(PermissionError):
        m.verify("D06-001", mid, "self")
    h = m.write("D06-001", 1, "D06-001", "hypothesis", "Màu be bán chạy", "suy luận", 0.95)
    assert live.db.one("SELECT confidence FROM memories WHERE id=?", (h,))["confidence"] <= 0.5
    with pytest.raises(ValueError):
        m.verify("D20-003", h, "x")
    m.verify("D20-003", mid, "đối chiếu 30 ngày đơn")
    assert m.read("D07-001", 8, "company")[0]["verified"] == 1
    root = m.export_second_brain("D06-001", tmp_path / "brains")
    assert (root / "memory" / "MEMORY.md").exists() and list((root / "memory" / "facts").glob("*.md"))


# ---------- goal engine / tasks / self-healing (criteria 3, 4, 10, 16, 18, 19) ----------
def test_task_state_machine_and_independent_review(live):
    g = live.goals
    with pytest.raises(ValueError):
        g.add_task("x", "noop", assignee="D16-002", reviewer="D16-002")
    t = g.add_task("x", "noop", goal="G-PLATFORM", assignee="D16-002", reviewer="D16-001")
    with pytest.raises(TransitionError):
        g.move(t, "DONE", "D16-002")
    live.tick()
    states = [e["to_state"] for e in g.events(t)]
    assert states == ["PENDING", "READY", "RUNNING", "REVIEW", "VERIFIED", "DONE"]
    assert g.events(t)[-1]["actor"] == "D16-001"


def test_dependencies(live):
    g = live.goals
    a = g.add_task("a", "noop", needs_review=False)
    b = g.add_task("b", "noop", deps=[a], needs_review=False)
    g.promote_ready()
    assert g.task(b)["state"] == "BLOCKED"
    live.tick()
    live.tick()
    assert g.task(b)["state"] == "DONE"


def test_retry_then_dead_letter(live):
    calls = {"n": 0}

    def boom(t):
        calls["n"] += 1
        raise RuntimeError("API thất bại")
    live.handlers["boom"] = boom
    t = live.goals.add_task("flaky", "boom", max_attempts=2, needs_review=False)
    live.tick()
    assert live.goals.task(t)["state"] == "RETRY" or live.goals.task(t)["state"] == "READY"
    live.db.x("UPDATE tasks SET not_before=0 WHERE id=?", (t,))
    live.tick()
    live.db.x("UPDATE tasks SET not_before=0 WHERE id=?", (t,))
    live.tick()
    assert live.goals.task(t)["state"] == "FAILED"
    assert live.db.one("SELECT 1 FROM dead_letter WHERE task=?", (t,))
    assert calls["n"] == 2


def test_stale_lease_recovered_after_crash(tmp_path, monkeypatch):
    monkeypatch.delenv("MMC_OS_URL", raising=False)
    c = Corporation(tmp_path / "s")
    c.init()
    t = c.goals.add_task("long job", "noop", needs_review=False)
    c.goals.promote_ready()
    claimed = c.goals.claim(lease_s=-1)  # simulate a worker that died mid-run
    assert claimed["id"] == t
    c.db.close()
    c2 = Corporation(tmp_path / "s")  # restart: same state, nothing starts over
    assert c2.agents.counts()["dormant"] == 492
    c2.tick()
    c2.db.x("UPDATE tasks SET not_before=0 WHERE id=?", (t,))
    c2.tick()
    assert c2.goals.task(t)["state"] == "DONE"


def test_circuit_breaker(live):
    live.handlers["down"] = lambda t: (_ for _ in ()).throw(OSError("mất kết nối"))
    for i in range(3):
        live.goals.add_task(f"d{i}", "down", executor="shop_api", max_attempts=1, needs_review=False)
    live.tick()
    assert live.breaker_open("shop_api")
    assert any(e["kind"] == "circuit_open" for e in live.gov.open_exceptions())


def test_scheduler_respects_modes_and_owners(live):
    live.db.set_meta("mode:AUDIT", "0")
    live.db.x("UPDATE schedules SET last_run=NULL")
    live.tick()
    kinds = {r["kind"] for r in live.db.q("SELECT kind FROM tasks")}
    assert "audit_verify" not in kinds and "health_check" in kinds
    h = live.db.one("SELECT assignee, reviewer, state FROM tasks WHERE kind='health_check'")
    assert h == {"assignee": "D16-004", "reviewer": "D16-001", "state": "DONE"}


def test_goal_tree_rollup(live):
    live.goals.create("Mở TikTok Shop", "D07-001", "shop chạy", ["có đơn thật"], parent="G-REVENUE", gid="G-TT")
    a = live.goals.add_task("a", "noop", goal="G-TT", needs_review=False)
    live.goals.add_task("b", "noop", goal="G-TT", deps=["missing"], needs_review=False)
    live.tick()
    assert live.goals.rollup("G-TT") == 0.5
    assert live.goals.tree("G-ROOT")[0]["children"]


# ---------- integration with MinMin OS / Office over real HTTP (criteria 1, 2, 25) ----------
class FakeHub(BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeHub.calls.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        if self.headers.get("Authorization") != "Bearer good":
            self.send_response(401)
            self.end_headers()
            return
        m = body["method"]
        if m == "tools/list":
            res = {"tools": [{"name": "minmin_task"}, {"name": "du_an_danh_sach"}]}
        elif m == "tools/call":
            name = body["params"]["name"]
            txt = {"minmin_task": "Đã giao việc K-17 vào Bảng việc", "du_an_danh_sach": "DA-0001 Ra mắt BST Tết"}[name]
            res = {"content": [{"type": "text", "text": txt}]}
        else:
            res = {"protocolVersion": "2025-06-18"}
        out = json.dumps({"jsonrpc": "2.0", "id": body["id"], "result": res}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


@pytest.fixture
def hub():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeHub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    FakeHub.calls.clear()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_delegate_to_minmin_os_and_read_office(tmp_path, monkeypatch, hub):
    monkeypatch.setenv("MMC_OS_URL", hub)
    monkeypatch.setenv("MMC_OS_HUB_TOKEN", "good")
    monkeypatch.setenv("MMC_OS_BRAIN_DIR", "/brains/minmin")
    monkeypatch.setenv("MMC_OFFICE_URL", hub)
    monkeypatch.setenv("MMC_OFFICE_TOKEN", "good")
    c = Corporation(tmp_path / "s")
    c.init()
    pilot.launch_pilot(c)
    t = c.goals.add_task("Nghiên cứu 10 mẫu váy công sở bán chạy", "os_delegate", goal="G-REVENUE",
                         payload={"prompt": "Tìm 10 mẫu, ghi nguồn"}, assignee="D04-001", reviewer="EXE-CSO",
                         executor="minmin_os", acceptance="10 mẫu có link nguồn")
    c.goals.add_task("sync", "office_sync", needs_review=False)
    c.tick()
    assert c.goals.task(t)["state"] == "DONE"
    path, headers, body = next(x for x in FakeHub.calls if x[2].get("params", {}).get("name") == "minmin_task")
    assert path == "/hub/mcp" and headers["x-minmin-vault"] == "/brains/minmin" and headers["x-minmin-mode"] == "safe"
    assert body["params"]["arguments"]["op"] == "add" and body["params"]["arguments"]["mode"] == "suggest"
    assert any(x[0] == "/mcp" and x[2]["params"].get("name") == "du_an_danh_sach" for x in FakeHub.calls)
    assert c.memory.read("SYSTEM", 5, "company")[0]["content"].startswith("Office dự án: DA-0001")
    r = c._h_connectors({})
    assert r["probe"]["MinMin OS"] == {"ok": True, "tools": 2}


def test_bad_token_blocks_and_reports(tmp_path, monkeypatch, hub):
    monkeypatch.setenv("MMC_OS_URL", hub)
    monkeypatch.setenv("MMC_OS_HUB_TOKEN", "bad")
    c = Corporation(tmp_path / "s")
    c.init()
    t = c.goals.add_task("x", "os_delegate", executor="minmin_os", needs_review=False)
    c.tick()
    assert c.goals.task(t)["state"] == "BLOCKED"
    assert any("HTTP 401" in e["detail"] for e in c.gov.open_exceptions())


def test_unconfigured_connector_blocks_not_fakes(corp):
    t = corp.goals.add_task("đăng bài", "os_delegate", executor="minmin_os", needs_review=False)
    corp.tick()
    assert corp.goals.task(t)["state"] == "BLOCKED"
    assert corp.db.one("SELECT status FROM business_units WHERE id='B02'")["status"] == "blocked"


def test_export_agent_to_minmin_os_format(live, tmp_path):
    p = live.agents.export_os_agent("D06-001", tmp_path / "brain")
    txt = p.read_text(encoding="utf-8")
    assert p.parent.name == "agents" and txt.startswith("---\ntype: agent\nslug: mmc-")
    assert "tags: [minmin-corporation" in txt and "—" not in txt


# ---------- finance & money loop (criteria 24, 26) ----------
def test_finance_real_vs_test_and_reconcilable(live, tmp_path):
    b = live.business
    with pytest.raises(ValueError):
        b.record("B01", "revenue", "recognized", 100, "real", "demo", "1", "2026-12-15")
    b.record("B01", "revenue", "collected", 500_000, "real", "pancake_pos", "ORD-1", "2026-12-15")
    b.record("B01", "cogs", "recognized", 200_000, "real", "pancake_pos", "ORD-1-COGS", "2026-12-15")
    b.record("B01", "revenue", "collected", 9_000_000, "test", "test-fixture", "T1", "2026-12-15")
    assert not b.record("B01", "revenue", "collected", 500_000, "real", "pancake_pos", "ORD-1", "2026-12-15"), "dedupe"
    csvp = tmp_path / "c.csv"
    csvp.write_text("unit,category,stage,amount_vnd,source_ref,occurred_at\nB04,commission,commission_pending,30000,AF-9,2026-12-14\n")
    assert b.import_csv(str(csvp), "tiktok_affiliate_export", "real") == {"added": 1, "duplicates": 0}
    p = b.pnl(provenance="real")
    assert p["net_profit"] == 300_000 and p["commission_pending"] == 30_000
    assert b.pnl("B01", "test")["revenue_recognized"] == 9_000_000


def test_opportunity_pipeline_gates(live):
    b = live.business
    oid = b.new_opportunity("D04-001", "Đầm suông linen Tết", "tìm kiếm tăng 40%", unit="B02")
    b.advance("D04-001", oid, {})
    with pytest.raises(ValueError):
        b.advance("D05-001", oid, {"price_vnd": 350000})
    assert b.advance("D05-001", oid, {"price_vnd": 350000, "unit_cost_vnd": 150000, "fees_vnd": 60000,
                                      "expected_cvr": 0.02}) == "VALIDATE"
    for _ in range(2):
        b.advance("D07-001", oid, {})
    with pytest.raises(ValueError):
        b.advance("D07-001", oid, {})  # PUBLISH needs compliance
    with pytest.raises(PermissionError):
        b.advance("D07-001", oid, {"compliance_ok": True})  # B02 has no real TikTok Shop connection
    loser = b.new_opportunity("D04-001", "lỗ", "x")
    b.advance("D04-001", loser, {})
    b.advance("D05-001", loser, {"price_vnd": 100, "unit_cost_vnd": 90, "fees_vnd": 20, "expected_cvr": .1})
    assert live.db.one("SELECT decision FROM opportunities WHERE id=?", (loser,))["decision"] == "rejected:no_margin"


# ---------- evolution & software factory (criteria 15, 17) ----------
def test_evolution_needs_measured_gain_independent_review_and_rolls_back(live):
    e = live.evolution
    with pytest.raises(PermissionError):
        e.propose("D16-002", "governance.levels", "h", "m", 1)
    iid = e.propose("D16-002", "scheduler.health_every_s", "chạy 120s bắt lỗi sớm hơn", "mttr_min", 120,
                    higher_is_better=False)
    e.record_experiment(iid, baseline=20.0, candidate=19.9)
    assert e.review("D16-001", iid)["approved"] is False
    iid2 = e.propose("D16-002", "scheduler.health_every_s", "h", "mttr_min", 120, higher_is_better=False)
    e.record_experiment(iid2, 20.0, 12.0)
    with pytest.raises(PermissionError):
        e.review("D16-002", iid2)
    assert e.review("D16-001", iid2)["approved"]
    cfg = {"scheduler.health_every_s": 300}
    cfg = pilot._approve(live, "EXE-CTO", "EXE-CEO", "apply_improvement", lambda ap: e.deploy("EXE-CTO", iid2, cfg, ap))
    assert cfg["scheduler.health_every_s"] == 120
    assert e.rollback("EXE-CTO", iid2, cfg)["scheduler.health_every_s"] == 300


def test_app_registry_refuses_untested_release(live):
    a = live.apps
    a.register("D16-001", "mmc", "MINMIN CORPORATION", "runtime", "haincbbg-coder/minmin-corporation", "0.1.0")
    with pytest.raises(ValueError):
        a.release("EXE-CTO", "mmc")
    a.record_tests("mmc", 40, 0)
    pilot._approve(live, "EXE-CTO", "EXE-CEO", "deploy_internal_app", lambda ap: a.release("EXE-CTO", "mmc", ap))
    assert a.all()[0]["status"] == "released"


# ---------- pilot, report, command center (criteria 9, 22, 27) ----------
def test_pilot_and_work_based_payroll(live):
    assert live.agents.counts()["active"] == 8 + len(pilot.PILOT)
    live.tick()
    scored = pilot.score_from_work(live, time.strftime("%Y-%m"))
    assert scored and all(s[1] == 100.0 for s in scored)
    res = pilot.run_payroll(live, time.strftime("%Y-%m"))
    assert res["ok"] and res["posted"] == len(scored)
    assert live.ledger.verify()["ok"]


def test_owner_report_labels_sources(live):
    from minmincorp.reports import owner_report
    r = owner_report(live)
    md = Path(r["path"]).read_text(encoding="utf-8")
    assert "Tài chính THẬT" in md and "KHÔNG cộng vào lợi nhuận" in md and "Chưa có giao dịch thật" in md
    assert "B02 cần kết nối: tiktok_shop" in md


def test_command_center_auth_and_api(live, monkeypatch):
    from minmincorp.server import make_handler
    monkeypatch.setenv("MMC_OWNER_TOKEN", "owner-secret")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(live, "owner-secret"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(p, body=None, tok="owner-secret"):
        req = urllib.request.Request(base + p, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    try:
        assert call("/api/overview", tok="wrong")[0] == 401
        assert b"MINMIN CORPORATION" in urllib.request.urlopen(base + "/").read()
        code, o = call("/api/overview")
        assert code == 200 and o["agents"]["active"] == 34 and o["pnl_real"]["net_profit"] == 0
        for p in ("org", "goals", "tasks", "business", "finance", "mincoin", "payroll", "approvals", "audit",
                  "exceptions", "health", "apps", "improvements", "agents/EXE-CEO", "report"):
            assert call("/api/" + p)[0] == 200, p
        assert call("/api/chat", {"agent": "EXE-CEO", "message": "Tuần này ưu tiên gì?"})[0] == 200
        assert call("/api/stop", {})[1] == {"stopped": True}
        assert call("/api/overview")[1]["emergency_stop"] is True
        assert call("/api/resume", {})[1] == {"stopped": False}
    finally:
        srv.shutdown()


def test_load_500_agents_many_tasks(live):
    for i in range(2000):
        live.goals.add_task(f"t{i}", "noop", needs_review=False, priority=i % 9)
    t0 = time.time()
    live.goals.promote_ready()
    n = 0
    while live.run_one():
        n += 1
    dt = time.time() - t0
    assert n >= 2000 and dt < 60, f"{n} tasks in {dt:.1f}s"
