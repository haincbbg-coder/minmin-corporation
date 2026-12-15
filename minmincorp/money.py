"""Money loop, closed end to end with tools that already exist.

1. `money_discover` (MONEY schedule, round robin over units) delegates one research job to the
   owner's MinMin OS brain (`minmin_task`, mode suggest = read only) asking for ONE opportunity as a
   JSON block with cited sources.
2. `os_result` reads that job back from MinMin OS (`GET /kanban/task/show`, full-scope API token).
   Still running -> retry with backoff. Done -> parse the block.
3. The parsed idea becomes an opportunity at RESEARCH with provenance `unverified`. It moves to
   VALIDATE (margin gate) only when every number is present AND at least one http(s) source is cited.
   Nothing here is revenue: opportunities never touch `fin_entries`.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from .connectors import ConnectorUnavailable, _read_token

BLOCK = "MMC_OPPORTUNITY"
NUM_FIELDS = ("price_vnd", "unit_cost_vnd", "fees_vnd", "expected_cvr")
# Units worth researching by the AI company (B00 is the owner's existing business)
RESEARCH_UNITS = [f"B{i:02d}" for i in range(1, 18)]

PROMPT = """Bạn là nhà nghiên cứu thị trường cho đơn vị kinh doanh {unit} ({name}, kênh {channel}) của MINMIN CORPORATION.
Tìm MỘT cơ hội kiếm tiền hợp pháp, vốn thấp, thử được trong 7 ngày, phù hợp thị trường Việt Nam.
Chỉ dùng số liệu có nguồn công khai (giá bán thật trên sàn, biểu phí nền tảng, tỉ lệ hoa hồng công bố). Không bịa số.
Nếu không tìm được nguồn cho một con số, ghi null.
Cuối câu trả lời, in đúng một khối sau (JSON hợp lệ, không chú thích):
{block}
{{"title": "...", "thesis": "vì sao có người mua", "price_vnd": 0, "unit_cost_vnd": 0, "fees_vnd": 0,
 "expected_cvr": 0.01, "sources": ["https://..."], "risks": ["..."]}}
END_{block}"""


def next_unit(corp) -> str:
    i = int(corp.db.meta("money:rr") or 0)
    corp.db.set_meta("money:rr", str(i + 1))
    return RESEARCH_UNITS[i % len(RESEARCH_UNITS)]


def discover(corp, unit: str | None = None, assignee: str = "D02-001", reviewer: str = "EXE-CSO") -> dict:
    """Queue one research job in MinMin OS plus the task that reads its result back."""
    unit = unit or next_unit(corp)
    u = corp.db.one("SELECT id, name, channel FROM business_units WHERE id=?", (unit,))
    if not u:
        raise ValueError(f"unknown unit {unit}")
    if (corp.db.one("SELECT status FROM agents WHERE id=?", (assignee,)) or {}).get("status") != "active":
        assignee, reviewer = "EXE-CSO", "EXE-COS"
    prompt = PROMPT.format(unit=u["id"], name=u["name"], channel=u["channel"], block=BLOCK)
    ask = corp.goals.add_task(f"Nghiên cứu cơ hội {u['id']} {u['name']}", "os_delegate", goal="G-REVENUE",
                              payload={"prompt": prompt, "mode": "suggest", "unit": unit},
                              assignee=assignee, reviewer=reviewer, executor="minmin_os",
                              acceptance="Có khối MMC_OPPORTUNITY với nguồn")
    read = corp.goals.add_task(f"Đọc kết quả nghiên cứu {u['id']}", "os_result", goal="G-REVENUE", deps=[ask],
                               payload={"from_task": ask, "on_result": "opportunity", "unit": unit},
                               assignee=assignee, reviewer=reviewer, executor="minmin_os_api", max_attempts=12)
    return {"unit": unit, "tasks": [ask, read]}


def parse_block(text: str) -> dict | None:
    m = re.search(BLOCK + r"\s*(\{.*?\})\s*END_" + BLOCK, text or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(1))
    except ValueError:
        return None
    return d if isinstance(d, dict) and d.get("title") else None


def _good_sources(d: dict) -> list[str]:
    return [s for s in (d.get("sources") or []) if isinstance(s, str) and re.match(r"https?://[^\s]+\.[^\s]+", s)]


def ingest_opportunity(corp, actor: str, unit: str, text: str, os_task: str) -> dict:
    d = parse_block(text)
    if not d:
        raise ValueError("kết quả không có khối MMC_OPPORTUNITY hợp lệ")
    oid = corp.business.new_opportunity(actor, str(d["title"])[:200], str(d.get("thesis") or "")[:2000], unit)
    sources = _good_sources(d)
    data = {"sources": sources, "risks": d.get("risks") or [], "os_task": os_task, "provenance": "unverified"}
    corp.business.advance(actor, oid, data)  # DISCOVER -> RESEARCH
    nums_ok = all(isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool) and d[k] >= 0
                  for k in NUM_FIELDS) and d.get("price_vnd", 0) > 0 and 0 < d.get("expected_cvr", 0) <= 1
    stage = "RESEARCH"
    if nums_ok and sources:
        stage = corp.business.advance(actor, oid, {**{k: d[k] for k in NUM_FIELDS}, "provenance": "estimate"})
    else:
        why = "thiếu nguồn" if not sources else "thiếu số liệu"
        corp.db.x("UPDATE opportunities SET decision=? WHERE id=?", (f"hold:{why}", oid))
    corp.memory.write(actor, 5, "company", "hypothesis", f"Cơ hội {oid} ({unit}): {d['title']}",
                      source=f"minmin_os:kanban:{os_task}", confidence=0.4)
    return {"opportunity": oid, "stage": stage, "sources": len(sources)}


def os_task_id(text: str) -> str | None:
    m = re.search(r"Mã việc:\s*([A-Za-z0-9_.:-]+)", text or "")
    return m.group(1) if m else None


def read_os_task(os_id: str, opener=None) -> dict:
    base = os.environ.get("MMC_OS_URL", "").rstrip("/")
    tok = _read_token("MMC_OS_API_TOKEN", "MMC_OS_API_TOKEN_FILE")
    brain = os.environ.get("MMC_OS_BRAIN_DIR", "brain")
    if not base or not tok:
        raise ConnectorUnavailable("Chưa có MMC_OS_API_TOKEN (toàn quyền đọc /kanban) để đọc kết quả việc MinMin OS")
    q = urllib.parse.urlencode({"id": os_id, "brain": brain})
    req = urllib.request.Request(f"{base}/kanban/task/show?{q}",
                                 headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=30) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise ConnectorUnavailable(f"MinMin OS /kanban: HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:
        raise ConnectorUnavailable(f"MinMin OS /kanban: {e}") from e
    if not data.get("ok"):
        raise RuntimeError(f"MinMin OS: {data.get('error') or 'không thấy việc'}")
    return data["task"]


def os_result(corp, task, opener=None) -> dict:
    p = task["payload"]
    src = corp.goals.task(p["from_task"])
    res = src["result"] if isinstance(src["result"], dict) else {}
    os_id = res.get("os_task") or os_task_id(res.get("text", ""))
    if not os_id:
        raise ValueError("việc gốc không có mã việc MinMin OS")
    t = read_os_task(os_id, opener)
    st = t.get("status")
    if st in ("cancelled",):
        return {"ok": False, "error": f"việc MinMin OS {os_id} bị huỷ"}
    if st not in ("done", "review"):
        raise RuntimeError(f"việc MinMin OS {os_id} đang ở {st}")
    text = str(t.get("result") or "")
    out = {"ok": True, "os_task": os_id, "status": st, "chars": len(text)}
    if p.get("on_result") == "opportunity":
        try:
            out.update(ingest_opportunity(corp, task["assignee"] or "EXE-CSO", p["unit"], text, os_id))
        except ValueError as e:  # the brain answered without a usable block: record it, do not loop
            corp.gov.exception("money_parse", f"{os_id}: {e}", needs_owner=False)
            out.update({"ingested": False, "reason": str(e)})
    return out
