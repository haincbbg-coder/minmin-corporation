"""Phase 3: money loop closed through MinMin OS (delegate research -> read result -> gated opportunity)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from minmincorp import money, pilot
from minmincorp.runtime import Corporation

GOOD = ("Phân tích...\nMMC_OPPORTUNITY\n" + json.dumps({
    "title": "Túi vải in tên cửa hàng", "thesis": "Quán cà phê nhỏ cần quà tặng", "price_vnd": 89000,
    "unit_cost_vnd": 35000, "fees_vnd": 12000, "expected_cvr": 0.02,
    "sources": ["https://shopee.vn/search?keyword=tui+vai", "khong-phai-link"], "risks": ["tồn kho"]})
    + "\nEND_MMC_OPPORTUNITY")
NO_SOURCE = GOOD.replace('"https://shopee.vn/search?keyword=tui+vai", ', "")
NEGATIVE = GOOD.replace('"unit_cost_vnd": 35000', '"unit_cost_vnd": 95000')


class OS(BaseHTTPRequestHandler):
    status = "running"
    result = GOOD
    n = 0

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
        if self.headers.get("Authorization") != "Bearer api":
            return self._json(401, {})
        if self.path.startswith("/kanban/task/show?id=K-"):
            return self._json(200, {"ok": True, "task": {"id": "K-1", "status": OS.status, "result": OS.result}})
        return self._json(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers.get("Authorization") != "Bearer hub":
            return self._json(401, {})
        if body["method"] == "tools/call":
            OS.n += 1
            res = {"content": [{"type": "text", "text": f"Đã giao việc: x\nMã việc: K-{OS.n}\nMức quyền: suggest"}]}
        else:
            res = {"protocolVersion": "2025-06-18"}
        self._json(200, {"jsonrpc": "2.0", "id": body["id"], "result": res})


@pytest.fixture
def corp(tmp_path, monkeypatch):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), OS)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    for k in ("MMC_OFFICE_URL", "MMC_OFFICE_TOKEN", "MMC_OS_HUB_TOKEN_FILE", "MMC_OS_API_TOKEN_FILE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("MMC_OS_URL", url)
    monkeypatch.setenv("MMC_OS_HUB_TOKEN", "hub")
    monkeypatch.setenv("MMC_OS_API_TOKEN", "api")
    monkeypatch.setenv("MMC_OS_BRAIN_DIR", "/brains/b")
    OS.status, OS.result, OS.n = "running", GOOD, 0
    c = Corporation(tmp_path / "s")
    c.init()
    pilot.launch_pilot(c)
    yield c
    srv.shutdown()


def _finish(c, rounds=4):
    for _ in range(rounds):
        c.db.x("UPDATE tasks SET not_before=0")
        c.tick()


def test_parse_block():
    assert money.parse_block(GOOD)["price_vnd"] == 89000
    assert money.parse_block("không có khối") is None
    assert money.parse_block("MMC_OPPORTUNITY {sai json} END_MMC_OPPORTUNITY") is None
    assert money.os_task_id("Đã giao việc: a\nMã việc: K-42\n") == "K-42"


def test_full_money_loop_waits_then_validates(corp):
    out = money.discover(corp, "B10")
    ask, read = out["tasks"]
    corp.tick()
    assert corp.goals.task(ask)["state"] == "DONE"
    assert corp.goals.task(ask)["result"]["os_task"] == "K-1"
    corp.tick()  # deps satisfied -> the read-back runs
    assert corp.goals.task(read)["state"] == "RETRY"  # brain still working: wait, never invent
    assert not corp.business.opportunities()
    OS.status = "done"
    _finish(corp)
    assert corp.goals.task(read)["state"] == "DONE"
    op = corp.business.opportunities()[0]
    d = json.loads(op["data"])
    assert op["unit"] == "B10" and op["stage"] == "VALIDATE" and d["unit_margin_vnd"] == 42000
    assert d["sources"] == ["https://shopee.vn/search?keyword=tui+vai"]  # non-links dropped
    assert d["provenance"] == "estimate"
    assert corp.business.pnl(provenance="real")["entries"] == 0  # an idea is never revenue
    assert corp.business.pnl(provenance="estimate")["entries"] == 0


def test_no_source_is_held_at_research(corp):
    OS.status, OS.result = "done", NO_SOURCE
    money.discover(corp, "B11")
    _finish(corp)
    op = corp.business.opportunities()[0]
    assert op["stage"] == "RESEARCH" and op["decision"] == "hold:thiếu nguồn"


def test_negative_margin_rejected(corp):
    OS.status, OS.result = "done", NEGATIVE
    money.discover(corp, "B12")
    _finish(corp)
    op = corp.business.opportunities()[0]
    assert op["decision"] == "rejected:no_margin"


def test_unparseable_answer_recorded_not_looped(corp):
    OS.status, OS.result = "done", "Tôi không tìm được cơ hội nào."
    _, read = money.discover(corp, "B13")["tasks"]
    _finish(corp)
    t = corp.goals.task(read)
    assert t["state"] == "DONE" and t["result"]["ingested"] is False
    assert any(e["kind"] == "money_parse" for e in corp.gov.open_exceptions())


def test_schedule_round_robin_and_skip_when_unconfigured(corp, monkeypatch):
    corp.db.x("UPDATE schedules SET last_run=NULL")
    corp.tick()
    first = {o["unit"] for o in corp.db.q("SELECT json_extract(payload,'$.unit') unit FROM tasks WHERE kind='os_result'")}
    assert first == {"B01"}
    assert money.next_unit(corp) == "B02"
    monkeypatch.delenv("MMC_OS_HUB_TOKEN")
    c2 = Corporation(corp.state_dir)
    assert "skipped" in c2._h_money_discover({"payload": {}})
