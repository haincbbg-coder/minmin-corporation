"""Persistent Goal Engine: scheduler, dispatcher, independent review, watchdog, circuit breaker,
dead-letter queue, checkpoints and operating modes. All state lives in SQLite, so a restart
continues exactly where it stopped (expired leases are retried, nothing starts over).
"""
from __future__ import annotations

import json
import os
import signal
import time
import traceback
from pathlib import Path

from . import connectors
from .agents import Registry
from .business import Business
from .db import DB, dumps, loads, now
from .evolution import AppRegistry, Evolution
from .goals import Goals
from .governance import Denied, Governance, NeedsApproval
from .ledger import Ledger
from .meetings import Meetings
from .memory import Memory
from .payroll import Payroll

MODES = {
    "GOAL": "Theo đuổi mục tiêu", "WATCH": "Theo dõi thị trường và hệ thống", "AUTOPILOT": "Tự vận hành",
    "MONEY": "Tìm cơ hội doanh thu", "BUILD": "Phát triển ứng dụng", "LEARNING": "Tự học",
    "EVOLUTION": "Tự cải tiến", "RECOVERY": "Tự khắc phục lỗi", "GUARDIAN": "Bảo vệ tài sản và dữ liệu",
    "AUDIT": "Kiểm toán độc lập",
}

DEFAULT_SCHEDULES = [
    # name, mode, every_s, task_kind, payload, max_per_day
    ("health", "RECOVERY", 300, "health_check", {}, 288),
    ("audit", "AUDIT", 3600, "audit_verify", {}, 24),
    ("guardian", "GUARDIAN", 900, "guardian_scan", {}, 96),
    ("connectors", "WATCH", 1800, "connector_probe", {}, 48),
    ("daily_report", "AUTOPILOT", 86400, "owner_report", {}, 1),
    ("checkpoint", "GOAL", 1800, "checkpoint", {}, 48),
    ("goal_rollup", "GOAL", 600, "goal_rollup", {}, 144),
    ("office_sync", "WATCH", 3600, "office_sync", {}, 24),
    ("office_finance", "MONEY", 3600, "office_finance", {"days": 3}, 24),
    ("os_usage", "WATCH", 86400, "os_usage", {}, 1),
    ("money_discover", "MONEY", 43200, "money_discover", {}, 2),
]

BREAKER_THRESHOLD = 3
BREAKER_COOLDOWN = 600


class Corporation:
    """Facade wiring all subsystems on one database."""

    def __init__(self, state_dir: str | Path, os_opener=None, office_opener=None):
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.db = DB(self.state_dir / "corporation.sqlite3")
        self.gov = Governance(self.db)
        self.ledger = Ledger(self.db, self.gov, self.state_dir / "ledger.key")
        self.agents = Registry(self.db, self.gov)
        self.memory = Memory(self.db, self.gov)
        self.goals = Goals(self.db)
        self.payroll = Payroll(self.db, self.gov, self.ledger)
        self.business = Business(self.db, self.gov)
        self.evolution = Evolution(self.db, self.gov)
        self.apps = AppRegistry(self.db, self.gov)
        self.meetings = Meetings(self.db, self.gov, self.goals, self.ledger)
        self.http_opener = None  # tests inject a fake opener for plain HTTP reads (/usage, GitHub)
        self.os = connectors.minmin_os(os_opener)
        self.office = connectors.minmin_office(office_opener)
        self.handlers = {
            "health_check": self._h_health, "audit_verify": self._h_audit, "guardian_scan": self._h_guardian,
            "connector_probe": self._h_connectors, "owner_report": self._h_report, "checkpoint": self._h_checkpoint,
            "goal_rollup": self._h_rollup, "office_sync": self._h_office_sync, "os_delegate": self._h_os_delegate,
            "export_os_agents": self._h_export_os_agents, "office_finance": self._h_office_finance,
            "os_usage": self._h_os_usage, "ci_check": self._h_ci_check,
            "money_discover": self._h_money_discover, "os_result": self._h_os_result, "noop": lambda t: {"ok": True},
        }
        self.checkers = {"os_delegate": lambda t, r: bool(r.get("queued") or r.get("text"))
                         and not str(r.get("text", "")).startswith("CHƯA TẠO"),
                         "owner_report": lambda t, r: Path(r.get("path", "")).exists()}
        self._stop = False

    # ---------- bootstrap ----------
    def init(self) -> dict:
        created = self.agents.bootstrap()
        for eid in ("EXE-CEO", "EXE-COS", "EXE-COO", "EXE-CFO", "EXE-CTO", "EXE-CMO", "EXE-CHRO", "EXE-CSO"):
            self.agents.activate_executive(eid)
            self.ledger.open_account(f"W-{eid}", "wallet", eid)
        self.business.bootstrap()
        for name, mode, every, kind, payload, mpd in DEFAULT_SCHEDULES:
            self.db.x("INSERT OR IGNORE INTO schedules(name,mode,every_s,task_kind,payload,max_per_day) VALUES(?,?,?,?,?,?)",
                      (name, mode, every, kind, dumps(payload), mpd))
        for m in MODES:
            if self.db.meta(f"mode:{m}") is None:
                self.db.set_meta(f"mode:{m}", "1")
        root = self.goals.create(
            "Tạo lợi nhuận ròng thực tế, hợp pháp, bền vững cho chủ sở hữu", "EXE-CEO",
            "Lợi nhuận ròng thật > 0 đã đối soát", ["Có giao dịch thật đã đối soát", "Lãi ròng thật > 0 hai kỳ liên tiếp"],
            gid="G-ROOT", stop_conditions=["Emergency stop", "Vi phạm pháp luật hoặc chính sách nền tảng"])
        self.goals.create("Vận hành nền tảng công ty AI ổn định, có kiểm soát", "EXE-CTO",
                          "Runtime chạy liên tục, tự phục hồi, kiểm toán xanh",
                          ["Audit chain hợp lệ", "Ledger hợp lệ", "Không task treo quá 1 lease"], parent=root, gid="G-PLATFORM")
        self.goals.create("Mở kênh doanh thu đầu tiên trong phạm vi được cấp quyền", "EXE-CSO",
                          "Ít nhất một đơn vị kinh doanh có kết nối thật và giao dịch thật",
                          ["Một đơn vị kinh doanh ở trạng thái ready", "Có giao dịch real đầu tiên"], parent=root, gid="G-REVENUE")
        self.goals.create("Ban điều hành và công ty thử nghiệm 20-30 Agent", "EXE-CHRO",
                          "Ban điều hành active, 20-30 Agent qua thử việc có bằng chứng",
                          ["8 executive active", ">= 20 agent active sau thử việc"], parent=root, gid="G-PILOT")
        self.gov.audit("SYSTEM", "init", None, {"agents_created": created}, "GREEN", "executed")
        return {"agents_created": created, "agents": self.agents.counts()}

    # ---------- scheduler ----------
    def mode_on(self, mode: str) -> bool:
        return self.db.meta(f"mode:{mode}") == "1"

    def schedule_due(self) -> int:
        n = 0
        t = now()
        day = time.strftime("%Y-%m-%d")
        for s in self.db.q("SELECT * FROM schedules WHERE enabled=1"):
            if not self.mode_on(s["mode"]):
                continue
            if s["last_run"] and t - s["last_run"] < s["every_s"]:
                continue
            key = f"sched_count:{s['name']}:{day}"
            cnt = int(self.db.meta(key) or 0)
            if cnt >= s["max_per_day"]:
                continue
            open_ = self.db.one("SELECT 1 FROM tasks WHERE kind=? AND state NOT IN ('DONE','CANCELLED','FAILED') "
                                "AND json_extract(payload,'$._schedule')=?", (s["task_kind"], s["name"]))
            if open_:
                continue
            p = {**loads(s["payload"], {}), "_schedule": s["name"]}
            ag, rv = p.get("_assignee"), p.get("_reviewer")
            if ag and (self.db.one("SELECT status FROM agents WHERE id=?", (ag,)) or {}).get("status") != "active":
                ag = rv = None  # owner of the job left: run as system, never silently drop the job
            p["_needs_review"] = bool(ag)
            self.goals.add_task(f"[{s['mode']}] {s['name']}", s["task_kind"], goal="G-PLATFORM", payload=p,
                                assignee=ag, reviewer=rv, executor="local", priority=3, needs_review=bool(ag))
            self.db.x("UPDATE schedules SET last_run=? WHERE name=?", (t, s["name"]))
            self.db.set_meta(key, str(cnt + 1))
            n += 1
        return n

    # ---------- breaker ----------
    def breaker_open(self, name: str) -> bool:
        b = self.db.one("SELECT * FROM breakers WHERE name=?", (name,))
        return bool(b and b["open_until"] and b["open_until"] > now())

    def _breaker(self, name: str, ok: bool):
        if ok:
            self.db.x("INSERT INTO breakers(name,failures) VALUES(?,0) ON CONFLICT(name) DO UPDATE SET failures=0, open_until=NULL",
                      (name,))
            return
        self.db.x("INSERT INTO breakers(name,failures) VALUES(?,1) ON CONFLICT(name) DO UPDATE SET failures=failures+1", (name,))
        b = self.db.one("SELECT failures FROM breakers WHERE name=?", (name,))
        if b["failures"] >= BREAKER_THRESHOLD:
            self.db.x("UPDATE breakers SET open_until=? WHERE name=?", (now() + BREAKER_COOLDOWN, name))
            self.gov.exception("circuit_open", f"{name} lỗi {b['failures']} lần liên tiếp, tạm ngắt {BREAKER_COOLDOWN}s",
                               needs_owner=False)

    # ---------- watchdog ----------
    def watchdog(self) -> dict:
        t = now()
        stale = self.db.q("SELECT id, attempts, max_attempts FROM tasks WHERE state='RUNNING' AND lease_until<?", (t,))
        for s in stale:
            self._fail(s["id"], "lease expired (agent/executor không phản hồi)")
        retried = 0
        for r in self.db.q("SELECT id, attempts FROM tasks WHERE state='RETRY'"):
            backoff = min(3600, 30 * (2 ** max(0, r["attempts"] - 1)))
            self.goals.move(r["id"], "READY", "WATCHDOG", f"retry after {backoff}s", not_before=t + backoff)
            retried += 1
        return {"stale": len(stale), "retried": retried}

    def _fail(self, tid: str, error: str):
        task = self.goals.task(tid)
        if task["attempts"] >= task["max_attempts"]:
            self.goals.move(tid, "FAILED", "WATCHDOG", error[:500], error=error[:4000], lease_until=None)
            self.db.x("INSERT OR REPLACE INTO dead_letter(task,reason,at) VALUES(?,?,?)", (tid, error[:1000], now()))
            self.gov.exception("dead_letter", f"{tid} {task['title']}: {error[:200]}", needs_owner=False)
        else:
            self.goals.move(tid, "RETRY", "WATCHDOG", error[:500], error=error[:4000], lease_until=None)

    # ---------- dispatch ----------
    def run_one(self) -> dict | None:
        if self.gov.stopped():
            return None
        task = self.goals.claim()
        if not task:
            return None
        tid = task["id"]
        ex = task["executor"]
        if self.breaker_open(ex):
            self.goals.move(tid, "RETRY", "SCHEDULER", f"breaker {ex} open")
            self.db.x("UPDATE tasks SET attempts=attempts-1 WHERE id=?", (tid,))
            return {"task": tid, "state": "RETRY"}
        h = self.handlers.get(task["kind"])
        if task["assignee"]:
            try:
                self.agents.set_activity(task["assignee"], "Working")
            except Exception:
                pass
        try:
            if not h:
                raise LookupError(f"no handler for kind {task['kind']}")
            result = h(task) or {}
            self._breaker(ex, True)
        except connectors.ConnectorUnavailable as e:
            p = {**task["payload"], "_blocked_reason": "connector"}
            self.goals.move(tid, "BLOCKED", "SCHEDULER", str(e), payload=dumps(p), error=str(e), lease_until=None)
            self.gov.exception("connector_unavailable", str(e), needs_owner=True)
            return {"task": tid, "state": "BLOCKED"}
        except NeedsApproval as e:
            p = {**task["payload"], "_blocked_reason": "approval", "_approval": e.approval_id}
            self.goals.move(tid, "BLOCKED", "SCHEDULER", str(e), payload=dumps(p), lease_until=None)
            return {"task": tid, "state": "BLOCKED"}
        except Denied as e:
            self.goals.move(tid, "FAILED", "SCHEDULER", f"denied: {e}", error=str(e), lease_until=None)
            return {"task": tid, "state": "FAILED"}
        except Exception as e:  # self-healing: bounded retry, then dead letter
            self._breaker(ex, False)
            self._fail(tid, f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}")
            if task["assignee"]:
                self.agents.log(task["assignee"], "error", f"{task['title']}: {e}", tid)
            return {"task": tid, "state": self.goals.task(tid)["state"]}
        finally:
            if task["assignee"]:
                try:
                    self.agents.set_activity(task["assignee"], "Waiting")
                except Exception:
                    pass
        if task["payload"].get("_needs_review", True):
            self.goals.move(tid, "REVIEW", "EXECUTOR", "awaiting independent review", result=result, lease_until=None)
            self.review(tid)
        else:
            self.goals.move(tid, "DONE", "EXECUTOR", "done", result=result, lease_until=None)
        if task["assignee"]:
            self.agents.log(task["assignee"], "work", task["title"], tid)
        return {"task": tid, "state": self.goals.task(tid)["state"]}

    def review(self, tid: str) -> str:
        """Independent check: a checker function the executor does not control, attributed to the reviewer."""
        t = self.goals.task(tid)
        reviewer = t["reviewer"] or "EXE-COS"
        if reviewer == t["assignee"]:
            self.goals.move(tid, "FAILED", "REVIEW", "self-review refused")
            return "FAILED"
        res = t["result"] if isinstance(t["result"], dict) else {}
        check = self.checkers.get(t["kind"], lambda _t, r: bool(r) and not r.get("error"))
        if check(t, res):
            self.goals.move(tid, "VERIFIED", reviewer, "review passed")
            self.goals.move(tid, "DONE", reviewer, "accepted")
            return "DONE"
        self._fail(tid, "review failed: result did not meet acceptance")
        return self.goals.task(tid)["state"]

    def tick(self, max_tasks: int = 20) -> dict:
        if self.gov.stopped():
            return {"stopped": True}
        sched = self.schedule_due()
        self.goals.promote_ready()
        wd = self.watchdog()
        ran = []
        for _ in range(max_tasks):
            r = self.run_one()
            if not r:
                break
            ran.append(r)
        self.db.set_meta("last_tick", str(now()))
        return {"scheduled": sched, "watchdog": wd, "ran": ran}

    def run_forever(self, interval: float = 30.0, max_ticks: int | None = None):
        """Persistent runtime. SIGTERM/SIGINT -> checkpoint and exit cleanly."""
        def _stop(*_):
            self._stop = True
        try:
            signal.signal(signal.SIGTERM, _stop)
            signal.signal(signal.SIGINT, _stop)
        except ValueError:
            pass
        self.checkpoint("runtime_start")
        n = 0
        while not self._stop:
            try:
                self.tick()
            except Exception as e:
                self.gov.exception("tick_error", f"{type(e).__name__}: {e}", needs_owner=False)
            n += 1
            if max_ticks and n >= max_ticks:
                break
            for _ in range(int(interval * 10)):
                if self._stop:
                    break
                time.sleep(0.1)
        self.checkpoint("runtime_stop")

    # ---------- checkpoint ----------
    def snapshot(self) -> dict:
        return {"at": now(), "agents": self.agents.counts(), "tasks": self.goals.counts(),
                "goals": self.db.q("SELECT id, progress, status FROM goals"), "ledger": self.ledger.verify(),
                "audit": self.gov.verify_audit(), "emergency_stop": self.gov.stopped(),
                "real_budget_vnd": self.gov.real_budget(), "connectors": connectors.connector_status(),
                "open_exceptions": len(self.gov.open_exceptions()), "pending_approvals": len(self.gov.pending())}

    def checkpoint(self, label: str) -> dict:
        s = self.snapshot()
        self.db.x("INSERT INTO checkpoints(label,state,at) VALUES(?,?,?)", (label, dumps(s), now()))
        (self.state_dir / "PROJECT_STATE.json").write_text(json.dumps({"label": label, **s}, ensure_ascii=False, indent=2),
                                                           encoding="utf-8")
        return s

    # ---------- built-in handlers (real work on real internal state) ----------
    def _h_health(self, t):
        led, aud = self.ledger.verify(), self.gov.verify_audit()
        stuck = self.db.one("SELECT COUNT(*) n FROM tasks WHERE state='RUNNING' AND lease_until<?", (now(),))["n"]
        dl = self.db.one("SELECT COUNT(*) n FROM dead_letter")["n"]
        ok = led["ok"] and aud["ok"]
        if not ok:
            self.gov.exception("integrity", f"ledger={led} audit={aud}", needs_owner=True)
            self.gov.emergency_stop("SYSTEM", "integrity check failed")  # isolate: stop all mutating work
        return {"ok": ok, "ledger": led, "audit": aud, "stuck": stuck, "dead_letter": dl}

    def _h_audit(self, t):
        return {"ok": True, "ledger": self.ledger.verify(), "audit": self.gov.verify_audit(),
                "payroll_runs": self.db.q("SELECT period, status, total FROM payroll_runs")}

    def _h_guardian(self, t):
        findings = []
        wide = self.db.q("SELECT id, permissions FROM agents WHERE status IN ('active','probation')")
        for a in wide:
            p = loads(a["permissions"], [])
            if "*" in p or any(self.gov.level_of(x) == "RED" for x in p):
                findings.append(f"{a['id']} có quyền RED: {p}")
        denied = self.db.one("SELECT COUNT(*) n FROM audit_log WHERE decision LIKE 'denied%' AND at>?", (now() - 3600,))["n"]
        if denied > 50:
            findings.append(f"{denied} lệnh bị chặn trong 1 giờ")
        for f in findings:
            self.gov.exception("guardian", f, needs_owner=True)
        return {"ok": True, "findings": findings, "denied_last_hour": denied}

    def _h_connectors(self, t):
        self.business.refresh_status()
        st = connectors.connector_status()
        probe = {}
        for c in (self.os, self.office):
            if c.configured:
                try:
                    c.initialize()
                    probe[c.name] = {"ok": True, "tools": len(c.list_tools())}
                except Exception as e:
                    probe[c.name] = {"ok": False, "error": str(e)[:200]}
        return {"ok": True, "configured": st, "probe": probe}

    def _h_report(self, t):
        from .reports import owner_report
        return owner_report(self)

    def _h_checkpoint(self, t):
        s = self.checkpoint("scheduled")
        return {"ok": True, "tasks": s["tasks"]}

    def _h_rollup(self, t):
        return {"ok": True, "root_progress": self.goals.rollup("G-ROOT")}

    def _h_office_sync(self, t):
        if not self.office.configured:
            return {"ok": True, "skipped": "MinMin Office chưa cấu hình (MMC_OFFICE_URL, MMC_OFFICE_TOKEN)"}
        self.gov.check("SYSTEM", "read_connector", "minmin_office", {})
        txt = self.office.call("du_an_danh_sach", {})
        self.memory.write("SYSTEM", 5, "company", "observation", f"Office dự án: {txt[:3000]}",
                          source=f"minmin_office:du_an_danh_sach@{int(now())}", confidence=0.9)
        return {"ok": True, "chars": len(txt)}

    def _h_os_delegate(self, t):
        """Delegate real AI work to MinMin OS Kanban (`minmin_task`). The owner's chosen brain executes it."""
        p = t["payload"]
        actor = t["assignee"] or "EXE-COO"
        self.gov.check(actor, p.get("action", "research"), "minmin_os", {"title": t["title"]})
        if not self.gov.rate_ok("os_delegate", int(os.environ.get("MMC_OS_RATE_PER_MIN", "10"))):
            raise RuntimeError("rate limit os_delegate")
        args = {"op": "add", "title": f"[MMC {t['id']}] {t['title']}"[:200],
                "intent": (p.get("prompt") or t["title"]) + f"\n\nTiêu chí nghiệm thu: {t['acceptance'] or 'có bằng chứng'}",
                "mode": p.get("mode", "suggest")}
        if p.get("route"):
            args["route"] = p["route"]
        if p.get("chat_id"):
            args["chat_id"] = p["chat_id"]
        txt = self.os.call("minmin_task", args)
        if txt.strip().startswith("ERROR"):
            raise RuntimeError(txt[:500])
        from .money import os_task_id
        return {"queued": True, "os_task": os_task_id(txt), "text": txt[:2000]}

    def _h_export_os_agents(self, t):
        brain = os.environ.get("MMC_OS_BRAIN_DIR")
        if not brain:
            raise connectors.ConnectorUnavailable("MMC_OS_BRAIN_DIR chưa đặt (thư mục brain của MinMin OS)")
        ids = t["payload"].get("agents") or [r["id"] for r in self.db.q("SELECT id FROM agents WHERE status='active'")]
        paths = [str(self.agents.export_os_agent(a, brain)) for a in ids]
        return {"ok": True, "exported": len(paths)}

    def _h_office_finance(self, t):
        from . import sync
        if not self.office.configured:
            return {"ok": True, "skipped": "MinMin Office chưa cấu hình (MMC_OFFICE_URL, MMC_OFFICE_TOKEN)"}
        return sync.office_finance(self, int(t["payload"].get("days", 3)))

    def _h_os_usage(self, t):
        from . import sync
        if not (os.environ.get("MMC_OS_URL") and connectors._read_token("MMC_OS_API_TOKEN", "MMC_OS_API_TOKEN_FILE")):
            return {"ok": True, "skipped": "Chưa có MMC_OS_URL / MMC_OS_API_TOKEN"}
        return sync.os_usage(self, self.http_opener)

    def _h_ci_check(self, t):
        from . import factory
        return factory.ci_check(self, t, self.http_opener)

    def _h_money_discover(self, t):
        from . import money
        if not self.os.configured:
            return {"ok": True, "skipped": "MinMin OS chưa cấu hình (MMC_OS_URL, MMC_OS_HUB_TOKEN)"}
        return {"ok": True, **money.discover(self, t["payload"].get("unit"))}

    def _h_os_result(self, t):
        from . import money
        return money.os_result(self, t, self.http_opener)
