"""Owner Command Center: JSON API + one Vietnamese single-page UI. Stdlib http.server.

Binds 127.0.0.1 by default. Every /api call needs the owner token (header `Authorization: Bearer`).
Nothing on screen is invented: every number comes from the database.
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .db import loads
from .governance import Denied
from .runtime import MODES, Corporation

UI = Path(__file__).with_name("ui.html")


def owner_token(state_dir: Path) -> str:
    env = os.environ.get("MMC_OWNER_TOKEN")
    if env:
        return env
    p = state_dir / "owner.token"
    if not p.exists():
        p.write_text(secrets.token_urlsafe(32))
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
    return p.read_text().strip()


def api(corp: Corporation, method: str, path: str, body: dict) -> tuple[int, object]:
    db = corp.db
    parts = [p for p in path.split("/") if p][1:]  # drop 'api'
    head = parts[0] if parts else ""
    if method == "GET":
        if head == "overview":
            snap = corp.snapshot()
            return 200, {**snap, "pnl_real": corp.business.pnl(provenance="real"), "mincoin": corp.ledger.summary(),
                         "modes": {m: {"label": l, "on": corp.mode_on(m)} for m, l in MODES.items()},
                         "last_tick": db.meta("last_tick")}
        if head == "org":
            return 200, corp.agents.org_chart()
        if head == "agents" and len(parts) == 2:
            try:
                return 200, corp.agents.dna(parts[1])
            except KeyError:
                return 404, {"error": "không có agent"}
        if head == "agents":
            return 200, db.q("SELECT id,name,title,department,level,status,activity,model_tier FROM agents ORDER BY id")
        if head == "memory" and len(parts) == 2:
            return 200, db.q("SELECT id,tier,scope,kind,content,source,confidence,verified,version FROM memories "
                             "WHERE scope=? AND superseded_by IS NULL AND sensitive=0 ORDER BY id DESC LIMIT 200", (parts[1],))
        if head == "goals":
            return 200, corp.goals.tree()
        if head == "tasks":
            return 200, db.q("SELECT id,goal,title,kind,assignee,reviewer,executor,state,attempts,error,updated_at "
                             "FROM tasks ORDER BY updated_at DESC LIMIT 300")
        if head == "messages":
            return 200, db.q("SELECT * FROM messages ORDER BY id DESC LIMIT 200")
        if head == "business":
            return 200, {"units": corp.business.units(), "opportunities": corp.business.opportunities()}
        if head == "finance":
            out = {p: corp.business.pnl(provenance=p) for p in ("real", "test", "estimate", "unverified")}
            out["existing_B00"] = {"real": corp.business.pnl("B00", "real"), "estimate": corp.business.pnl("B00", "estimate")}
            return 200, out
        if head == "mincoin":
            return 200, {"summary": corp.ledger.summary(), "verify": corp.ledger.verify(),
                         "recent": db.q("SELECT tx_id,kind,debit,credit,amount,memo,actor,at FROM ledger ORDER BY seq DESC LIMIT 100")}
        if head == "payroll":
            runs = db.q("SELECT id,period,status,total,computed_by,confirmed_by,verified_by,posted_at,lines FROM payroll_runs")
            for r in runs:
                r["lines"] = loads(r["lines"], [])
            return 200, runs
        if head == "approvals":
            return 200, db.q("SELECT * FROM approvals ORDER BY created_at DESC LIMIT 200")
        if head == "audit":
            return 200, {"verify": corp.gov.verify_audit(),
                         "recent": db.q("SELECT seq,actor,action,target,level,decision,at FROM audit_log ORDER BY seq DESC LIMIT 200")}
        if head == "exceptions":
            return 200, corp.gov.open_exceptions()
        if head == "health":
            return 200, {"checkpoints": db.q("SELECT id,label,at FROM checkpoints ORDER BY id DESC LIMIT 20"),
                         "dead_letter": db.q("SELECT * FROM dead_letter"), "breakers": db.q("SELECT * FROM breakers"),
                         "schedules": db.q("SELECT * FROM schedules")}
        if head == "apps":
            return 200, corp.apps.all()
        if head == "improvements":
            return 200, db.q("SELECT * FROM improvements ORDER BY updated_at DESC")
        if head == "meetings" and len(parts) == 2:
            return 200, corp.meetings.get(parts[1])
        if head == "meetings":
            return 200, corp.meetings.all()
        if head == "report":
            from .reports import owner_report
            r = owner_report(corp)
            return 200, {"markdown": Path(r["path"]).read_text(encoding="utf-8"), **r}
        return 404, {"error": "không có"}
    if method == "POST":
        if head == "stop":
            corp.gov.emergency_stop("OWNER", body.get("reason", "chủ sở hữu bấm dừng"))
            return 200, {"stopped": True}
        if head == "resume":
            corp.gov.resume("OWNER")
            return 200, {"stopped": False}
        if head == "approvals" and len(parts) == 2:
            return 200, corp.gov.decide(parts[1], "OWNER", bool(body.get("approve")))
        if head == "budget":
            corp.gov.set_real_budget("OWNER", int(body["vnd"]))
            return 200, {"budget": corp.gov.real_budget()}
        if head == "mode" and body.get("mode") in MODES:
            db.set_meta(f"mode:{body['mode']}", "1" if body.get("on") else "0")
            corp.gov.audit("OWNER", "set_mode", body["mode"], body, "YELLOW", "executed")
            return 200, {"ok": True}
        if head == "chat":
            aid = body.get("agent")
            msg = (body.get("message") or "").strip()
            if not corp.agents.get(aid) or not msg:
                return 400, {"error": "cần agent và message"}
            db.x("INSERT INTO messages(sender,recipient,kind,body,at) VALUES('OWNER',?, 'owner_chat', ?, strftime('%s','now'))",
                 (aid, msg))
            a = corp.agents.get(aid)
            tid = corp.goals.add_task(f"Chủ sở hữu hỏi {a['name']}: {msg[:80]}", "os_delegate", goal="G-ROOT",
                                      payload={"prompt": f"{a['system_prompt']}\n\nChủ sở hữu hỏi: {msg}", "mode": "suggest"},
                                      assignee=aid if a["status"] == "active" else "EXE-COS", reviewer="EXE-COS"
                                      if aid != "EXE-COS" else "EXE-CEO", executor="minmin_os", priority=1)
            return 200, {"task": tid, "note": "Câu hỏi đã vào hàng đợi; bộ não MinMin OS trả lời khi kết nối đã cấu hình."}
        if head == "tick":
            return 200, corp.tick()
        if head == "money" and parts[1:] == ["discover"]:
            from .money import discover
            return 200, discover(corp, body.get("unit"))
        if head == "apps" and len(parts) == 1:
            from .factory import request_app
            return 200, request_app(corp, "OWNER", body["app_id"], body["name"], body["need"], body["repo"],
                                    body.get("branch") or f"mmc/{body['app_id']}")
        return 404, {"error": "không có"}
    return 405, {"error": "method"}


def make_handler(corp: Corporation, token: str):
    lock = threading.Lock()

    class H(BaseHTTPRequestHandler):
        server_version = "MinMinCorp/0.2"

        def log_message(self, *a):
            pass

        def _send(self, code, obj, ctype="application/json; charset=utf-8"):
            data = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                             "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(data)

        def _auth(self) -> bool:
            h = self.headers.get("Authorization", "")
            got = h[7:].strip() if h.lower().startswith("bearer ") else ""
            return bool(got) and hmac.compare_digest(got, token)

        def _do(self, method):
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                return self._send(200, UI.read_bytes(), "text/html; charset=utf-8")
            if not path.startswith("/api/"):
                return self._send(404, {"error": "không có"})
            if not self._auth():
                return self._send(401, {"error": "cần khoá chủ sở hữu"})
            body = {}
            if method == "POST":
                n = min(int(self.headers.get("Content-Length") or 0), 1_000_000)
                try:
                    body = json.loads(self.rfile.read(n) or b"{}")
                except ValueError:
                    return self._send(400, {"error": "JSON sai"})
            try:
                with lock:
                    code, out = api(corp, method, path, body)
            except (Denied, PermissionError, ValueError, KeyError) as e:
                code, out = 400, {"error": str(e)}
            except Exception as e:  # never leak internals
                corp.gov.exception("api_error", f"{type(e).__name__} at {path}", needs_owner=False)
                code, out = 500, {"error": "lỗi máy chủ"}
            self._send(code, out)

        def do_GET(self):
            self._do("GET")

        def do_POST(self):
            self._do("POST")

    return H


def serve(corp: Corporation, host: str = "127.0.0.1", port: int = 8787, with_runtime: bool = True,
          interval: float = 30.0):
    token = owner_token(corp.state_dir)
    srv = ThreadingHTTPServer((host, port), make_handler(corp, token))
    if with_runtime:
        threading.Thread(target=corp.run_forever, kwargs={"interval": interval}, daemon=True).start()
    print(f"MINMIN CORPORATION Command Center: http://{host}:{port}  (khoá chủ sở hữu: {corp.state_dir / 'owner.token'})")
    try:
        srv.serve_forever()
    finally:
        corp._stop = True
        corp.checkpoint("server_stop")
