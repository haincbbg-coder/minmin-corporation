"""Real-data sync jobs.

- Office finance: approved receipt/payment vouchers (`vouchers`, status da_duyet) read through the
  Office MCP tool `truy_van`, recorded as provenance=real in unit B00 with the voucher id as reference.
  B00 is the owner's existing business: it is reported apart from what the AI company earns.
- MinMin OS AI usage: `GET /usage/summary?period=yesterday` (Bearer API token scoped to /usage).
  `cost_est` is MinMin's API-price estimate; on a subscription plan no money moves per call, so it is
  recorded as provenance=estimate and never reduces real profit.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from .connectors import ConnectorUnavailable, _read_token

# Voucher category (Vietnamese, free text in Office) -> finance category
COST_MAP = [("quảng cáo", "ads"), ("ads", "ads"), ("vận chuyển", "shipping"), ("ship", "shipping"),
            ("phí sàn", "platform_fee"), ("hoàn", "returns"), ("thuế", "tax"), ("giá vốn", "cogs"),
            ("nhập hàng", "cogs"), ("ai", "ai_cost")]


def _cost_category(cat: str) -> str:
    c = (cat or "").lower()
    for k, v in COST_MAP:
        if k in c:
            return v
    return "other_cost"


def office_finance(corp, days: int = 7) -> dict:
    if not corp.office.configured:
        raise ConnectorUnavailable("MinMin Office chưa cấu hình (MMC_OFFICE_URL, MMC_OFFICE_TOKEN)")
    corp.gov.check("SYSTEM", "read_connector", "minmin_office:vouchers", {"days": days})
    added = dup = seen = 0
    truncated = []
    for i in range(days):
        day = time.strftime("%Y-%m-%d", time.localtime(time.time() - i * 86400))
        for kind in ("thu", "chi"):
            raw = corp.office.call("truy_van", {"bang": "vouchers", "tu_khoa": day,
                                                "loc": {"status": "da_duyet", "kind": kind}, "gioi_han": 50})
            try:
                data = json.loads(raw)
            except ValueError:
                raise RuntimeError(f"Office truy_van trả về không phải JSON: {raw[:200]}")
            if data.get("loi"):
                raise RuntimeError(f"Office: {data['loi']}")
            rows = data.get("ban_ghi", [])
            if data.get("tong_so", 0) > len(rows):
                truncated.append(f"{day}/{kind}: {len(rows)}/{data['tong_so']}")
            for v in rows:
                if str(v.get("date", ""))[:10] != day:
                    continue  # keyword matched another field
                seen += 1
                if kind == "thu":
                    cat, stage = "revenue", "collected"
                else:
                    cat, stage = _cost_category(v.get("category", "")), "recognized"
                ok = corp.business.record("B00", cat, stage, int(v.get("amount") or 0), "real", "minmin_office:voucher",
                                          str(v.get("id")), day, f"{v.get('number', '')} {v.get('category', '')}".strip())
                added += ok
                dup += not ok
    if truncated:
        corp.gov.exception("office_sync_truncated", "Office trả tối đa 50 phiếu mỗi lần: " + "; ".join(truncated[:5]),
                           needs_owner=False)
    return {"ok": True, "seen": seen, "added": added, "duplicates": dup, "truncated": truncated}


def os_usage(corp, opener=None) -> dict:
    base = os.environ.get("MMC_OS_URL", "").rstrip("/")
    tok = _read_token("MMC_OS_API_TOKEN", "MMC_OS_API_TOKEN_FILE")
    if not base or not tok:
        raise ConnectorUnavailable("Chưa có khoá API MinMin OS cho /usage (MMC_OS_API_TOKEN)")
    corp.gov.check("SYSTEM", "read_connector", "minmin_os:usage", {})
    req = urllib.request.Request(f"{base}/usage/summary?period=yesterday&refresh=1",
                                 headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=30) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise ConnectorUnavailable(f"MinMin OS /usage: HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:
        raise ConnectorUnavailable(f"MinMin OS /usage: {e}") from e
    k = data.get("kpi", {})
    day = (data.get("range") or [time.strftime("%Y-%m-%d")])[0]
    usd = float(k.get("cost_est") or 0)
    rate = int(os.environ.get("MMC_USD_VND", "26000"))
    vnd = int(round(usd * rate))
    added = False
    if vnd > 0:
        added = corp.business.record("B00", "ai_cost", "recognized", vnd, "estimate", "minmin_os:usage", f"usage:{day}",
                                     day, f"{k.get('tokens', 0)} token, {k.get('turns', 0)} lượt, ~{usd} USD giá API")
    corp.db.set_meta("ai_usage_last", json.dumps({"day": day, "tokens": k.get("tokens"), "turns": k.get("turns"),
                                                  "cost_est_usd": usd}))
    return {"ok": True, "day": day, "tokens": k.get("tokens"), "cost_est_usd": usd, "recorded": added}
