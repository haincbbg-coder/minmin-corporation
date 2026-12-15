"""Phase 2: real-data sync (Office vouchers, MinMin OS usage), AI meeting room, Software Factory CI gate."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from minmincorp import pilot
from minmincorp.factory import request_app
from minmincorp.runtime import Corporation
from minmincorp.server import api

TODAY = time.strftime("%Y-%m-%d")
ENV = ("MMC_OS_URL", "MMC_OS_HUB_TOKEN", "MMC_OS_API_TOKEN", "MMC_OFFICE_URL", "MMC_OFFICE_TOKEN",
       "MMC_OS_BRAIN_DIR", "MMC_GITHUB_TOKEN", "MMC_GITHUB_API")

VOUCHERS = [
    {"id": "PT-1", "kind": "thu", "amount": 2_500_000, "date": TODAY, "category": "Bán hàng", "status": "da_duyet",
     "number": "PT0001"},
    {"id": "PC-1", "kind": "chi", "amount": 700_000, "date": TODAY, "category": "Quảng cáo Facebook",
     "status": "da_duyet", "number": "PC0001"},
    {"id": "PC-2", "kind": "chi", "amount": 100_000, "date": "2020-01-01", "category": "Ghi chú " + TODAY,
     "status": "da_duyet", "number": "PC0002"},  # keyword hit on another field: must be ignored
]


class Fake(BaseHTTPRequestHandler):
    calls = []
    checks = {"status": "completed", "conclusion": "success"}

    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        out = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_GET(self):
        Fake.calls.append(("GET", self.path, self.headers.get("Authorization")))
        if self.headers.get("Authorization") != "Bearer good":
            return self._json(401, {"error": "auth"})
        if self.path.startswith("/usage/summary"):
            return self._json(200, {"range": ["2026-12-14", "2026-12-14"],
                                    "kpi": {"cost_est": 1.5, "tokens": 120000, "turns": 42}})
        if "/check-runs" in self.path:
            return self._json(200, {"check_runs": [{"name": "test", **Fake.checks}]})
        return self._json(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.calls.append(("POST", self.path, body))
        if self.headers.get("Authorization") != "Bearer good":
            return self._json(401, {})
        m = body["method"]
        if m == "tools/call":
            name, args = body["params"]["name"], body["params"]["arguments"]
            if name == "truy_van":
                rows = [v for v in VOUCHERS if args["tu_khoa"] in (v["date"] + v["category"])
                        and v["kind"] == args["loc"]["kind"] and v["status"] == args["loc"]["status"]]
                txt = json.dumps({"tong_so": len(rows), "ban_ghi": rows})
            else:
                txt = "Đã giao việc K-1"
            res = {"content": [{"type": "text", "text": txt}]}
        elif m == "tools/list":
            res = {"tools": [{"name": "truy_van"}]}
        else:
            res = {"protocolVersion": "2025-06-18"}
        self._json(200, {"jsonrpc": "2.0", "id": body["id"], "result": res})


@pytest.fixture
def fake():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    Fake.calls.clear()
    Fake.checks = {"status": "completed", "conclusion": "success"}
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture
def env(monkeypatch, fake):
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    return lambda **kv: [monkeypatch.setenv(k, v.replace("@", fake)) for k, v in kv.items()]


def make(tmp_path):
    c = Corporation(tmp_path / "s")
    c.init()
    pilot.launch_pilot(c)
    pilot.bootstrap_economy(c, "2026-12")
    return c


def test_office_vouchers_become_real_B00_entries_once(tmp_path, env):
    env(MMC_OFFICE_URL="@", MMC_OFFICE_TOKEN="good")
    c = make(tmp_path)
    t = c.goals.add_task("fin", "office_finance", payload={"days": 1}, assignee="D15-001", reviewer="D20-001")
    c.tick()
    assert c.goals.task(t)["state"] == "DONE"
    b00 = c.business.pnl("B00", "real")
    assert b00["cash_collected"] == 2_500_000 and b00["total_cost"] == 700_000 and b00["entries"] == 2
    cats = {r["category"] for r in c.db.q("SELECT category FROM fin_entries WHERE unit='B00'")}
    assert cats == {"revenue", "ads"}
    # existing business is never counted as AI-company profit
    assert c.business.pnl(provenance="real")["entries"] == 0
    assert c.business.pnl(provenance="real", include_existing=True)["entries"] == 2
    # idempotent: re-sync adds nothing
    r = c._h_office_finance({"payload": {"days": 1}})
    assert r["added"] == 0 and r["duplicates"] == 2
    txt = open(c._h_report({})["path"], encoding="utf-8").read()
    assert "B00" in txt and "2.500.000 đ" in txt


def test_office_finance_skips_when_unconfigured(tmp_path, env):
    c = make(tmp_path)
    assert "skipped" in c._h_office_finance({"payload": {}})
    assert c.business.pnl("B00", "real")["entries"] == 0


def test_os_usage_is_estimate_not_real_cost(tmp_path, env, monkeypatch):
    env(MMC_OS_URL="@", MMC_OS_API_TOKEN="good")
    monkeypatch.setenv("MMC_USD_VND", "26000")
    c = make(tmp_path)
    r = c._h_os_usage({"payload": {}})
    assert r["recorded"] and r["day"] == "2026-12-14"
    assert c.business.pnl("B00", "estimate")["total_cost"] == 39_000
    assert c.business.pnl("B00", "real")["total_cost"] == 0
    assert c._h_os_usage({"payload": {}})["recorded"] is False  # same day only once
    assert any(x[0] == "GET" and x[1].startswith("/usage/summary?period=yesterday") for x in Fake.calls)


def test_os_usage_bad_token_blocks(tmp_path, env):
    env(MMC_OS_URL="@", MMC_OS_API_TOKEN="bad")
    c = make(tmp_path)
    t = c.goals.add_task("u", "os_usage", needs_review=False)
    c.tick()
    assert c.goals.task(t)["state"] == "BLOCKED"


def test_meeting_turn_cap_and_owned_actions(tmp_path, env):
    c = make(tmp_path)
    mid = c.meetings.open("EXE-CSO", ["Chọn kênh bán đầu tiên"], ["D04-001", "D06-001"], goal="G-REVENUE", max_turns=3)
    c.meetings.say(mid, "D04-001", "data", "Facebook có sẵn fanpage")
    c.meetings.say(mid, "D06-001", "proposal", "Bắt đầu với Pancake")
    c.meetings.say(mid, "EXE-CSO", "question", "Chi phí?")
    with pytest.raises(ValueError):
        c.meetings.say(mid, "D04-001", "answer", "vượt lượt")
    with pytest.raises(PermissionError):
        c.meetings.say(mid, "D05-001", "data", "không dự họp")
    with pytest.raises(PermissionError):
        c.meetings.close(mid, "D04-001", "x", [{"title": "y", "owner": "D04-001"}])
    with pytest.raises(ValueError):
        c.meetings.close(mid, "EXE-CSO", "kết luận", [])
    before = c.ledger.balance("B-D04") if c.db.one("SELECT 1 FROM accounts WHERE id='B-D04'") else None
    out = c.meetings.close(mid, "EXE-CSO", "Chọn Facebook + Pancake",
                           [{"title": "Lập checklist kết nối Pancake", "owner": "D04-001"}])
    task = c.goals.task(out["tasks"][0])
    assert task["assignee"] == "D04-001" and task["reviewer"] == "EXE-CSO" and task["goal"] == "G-REVENUE"
    assert c.meetings.get(mid)["status"] == "closed" and len(c.meetings.get(mid)["minutes"]) == 3
    assert before is None or c.ledger.verify()["ok"]
    with pytest.raises(ValueError):
        c.meetings.open("EXE-CSO", ["x"], ["D01-050"], goal="G-REVENUE")  # dormant seat cannot attend
    with pytest.raises(ValueError):
        c.meetings.open("EXE-CSO", ["x"], [], max_turns=3)  # no goal or task


def test_software_factory_chain_and_ci_gate(tmp_path, env):
    env(MMC_OS_URL="@", MMC_OS_HUB_TOKEN="good", MMC_GITHUB_TOKEN="good", MMC_GITHUB_API="@")
    c = make(tmp_path)
    out = request_app(c, "OWNER", "APP-INV", "Theo dõi tồn kho", "Cảnh báo hết hàng", "acme/inv", "mmc/inv")
    spec, build, ci = out["tasks"]
    for _ in range(3):
        c.tick()
    assert c.goals.task(spec)["state"] == "DONE" and c.goals.task(build)["state"] == "DONE"
    assert c.goals.task(ci)["state"] == "DONE"
    app = next(a for a in c.apps.all() if a["id"] == "APP-INV")
    assert app["status"] == "tested" and app["tests_passed"] == 1
    assert any(x[0] == "GET" and x[1].startswith("/repos/acme/inv/commits/mmc/inv/check-runs") for x in Fake.calls)
    with pytest.raises(ValueError):
        request_app(c, "OWNER", "X", "x", "x", "bad repo", "b")


def test_ci_pending_retries_and_red_marks_failing(tmp_path, env):
    env(MMC_GITHUB_TOKEN="good", MMC_GITHUB_API="@")
    c = make(tmp_path)
    c.apps.register("OWNER", "APP-X", "X", "x", "acme/x", "0.1.0")
    Fake.checks = {"status": "in_progress", "conclusion": None}
    t = c.goals.add_task("ci", "ci_check", payload={"repo": "acme/x", "ref": "b", "app": "APP-X"},
                         assignee="D16-004", reviewer="D20-003", executor="github", max_attempts=5)
    c.tick()
    assert c.goals.task(t)["state"] == "RETRY"
    Fake.checks = {"status": "completed", "conclusion": "failure"}
    c.db.x("UPDATE tasks SET state='READY', not_before=0 WHERE id=?", (t,))
    c.tick()
    assert next(a for a in c.apps.all() if a["id"] == "APP-X")["status"] == "failing"
    assert c.goals.task(t)["state"] in ("RETRY", "READY")


def test_api_meetings_finance_and_app_request(tmp_path, env):
    c = make(tmp_path)
    mid = c.meetings.open("EXE-CEO", ["a"], ["EXE-CFO"], goal="G-ROOT")
    code, ms = api(c, "GET", "/api/meetings", {})
    assert code == 200 and ms[0]["id"] == mid
    code, f = api(c, "GET", "/api/finance", {})
    assert code == 200 and "existing_B00" in f
    code, r = api(c, "POST", "/api/apps", {"app_id": "APP-1", "name": "A", "need": "n", "repo": "acme/a"})
    assert code == 200 and len(r["tasks"]) == 3
