"""Business portfolio (B01-B17), the money loop pipeline, and reconcilable finance.

Finance rule: every figure carries provenance (real | test | estimate | unverified) and a source.
Owner reports count only `real` entries toward revenue/profit. Demo data is never revenue.
"""
from __future__ import annotations

import csv
import uuid

from .db import DB, dumps, loads, now
from .connectors import connector_status
from .governance import Governance

UNITS = [
    # B00: the owner's existing business as recorded in MinMin Office. Shown separately: it is
    # real money, but it is NOT revenue created by the AI company.
    ("B00", "Doanh nghiệp hiện hữu (MinMin Office)", "D15", "office", ["minmin_office"]),
    ("B01", "Facebook Commerce", "D06", "facebook", ["facebook_pages", "pancake_pos"]),
    ("B02", "TikTok Shop", "D07", "tiktok", ["tiktok_shop"]),
    ("B03", "Shopee Commerce", "D08", "shopee", ["shopee_shop"]),
    ("B04", "TikTok Affiliate", "D09", "tiktok", ["tiktok_affiliate"]),
    ("B05", "Shopee Affiliate", "D09", "shopee", ["shopee_affiliate"]),
    ("B06", "Facebook Affiliate", "D09", "facebook", ["facebook_pages"]),
    ("B07", "YouTube Affiliate", "D09", "youtube", ["youtube"]),
    ("B08", "Content Monetization", "D10", "multi", ["facebook_pages", "youtube"]),
    ("B09", "Website Affiliate", "D09", "website", ["website"]),
    ("B10", "Digital Products", "D16", "website", ["website", "payment_gateway"]),
    ("B11", "Templates và tài nguyên số", "D11", "website", ["website", "payment_gateway"]),
    ("B12", "AI Creative Services", "D11", "multi", ["payment_gateway"]),
    ("B13", "Software Products", "D16", "website", ["website", "payment_gateway"]),
    ("B14", "SaaS", "D16", "website", ["website", "payment_gateway"]),
    ("B15", "Automation Services", "D16", "multi", ["payment_gateway"]),
    ("B16", "Private Label Brands", "D05", "multi", ["pancake_pos"]),
    ("B17", "Cơ hội kinh doanh mới", "D02", "multi", []),
]

STAGES = ["DISCOVER", "RESEARCH", "VALIDATE", "PLAN", "CREATE", "PUBLISH", "SELL", "MEASURE", "OPTIMIZE", "REINVEST"]
PROVENANCE = {"real", "test", "estimate", "unverified"}
FIN_STAGE = {"expected", "recognized", "collected", "commission_pending", "commission_paid"}
INCOME = {"revenue", "commission"}
EXISTING_UNITS = ("B00",)  # the owner's existing business: reported apart, never counted as AI-company profit
COST = {"cogs", "ads", "platform_fee", "ai_cost", "returns", "shipping", "tax", "other_cost"}


class Business:
    def __init__(self, db: DB, gov: Governance):
        self.db = db
        self.gov = gov

    def bootstrap(self):
        for bid, name, dept, channel, conns in UNITS:
            self.db.x("INSERT OR IGNORE INTO business_units(id,name,owner,channel,strategy,risk_metrics,expand_criteria,"
                      "stop_criteria,required_connectors) VALUES(?,?,?,?,?,?,?,?,?)",
                      (bid, name, f"{dept}-001", channel,
                       "Thử nghiệm nhỏ, đảo ngược được, chi phí thấp; mở rộng khi có lãi thật đã đối soát",
                       dumps(["return_rate", "cpa_vnd", "policy_violations", "cash_conversion_days"]),
                       dumps(["Lãi ròng thật > 0 trong 2 kỳ liên tiếp", "ROAS thật >= điểm hoà vốn x 1,2"]),
                       dumps(["Lỗ ròng thật 3 kỳ liên tiếp", "Vi phạm chính sách nền tảng", "Hết ngân sách được cấp"]),
                       dumps(conns)))
        self.refresh_status()

    def refresh_status(self):
        st = connector_status()
        for u in self.db.q("SELECT id, required_connectors, status FROM business_units"):
            need = loads(u["required_connectors"], [])
            missing = [c for c in need if not st.get(c)]
            new = "blocked" if missing else ("ready" if u["status"] == "blocked" else u["status"])
            if not need:
                new = "research"
            self.db.x("UPDATE business_units SET status=? WHERE id=?", (new, u["id"]))
            if missing:
                self.gov.exception("connector_missing", f"{u['id']} cần kết nối: {', '.join(missing)}", needs_owner=True)

    def units(self):
        rows = self.db.q("SELECT * FROM business_units ORDER BY id")
        for r in rows:
            for k in ("risk_metrics", "expand_criteria", "stop_criteria", "required_connectors"):
                r[k] = loads(r[k], [])
            r["pnl"] = self.pnl(r["id"])
        return rows

    # ---------- opportunity pipeline ----------
    def new_opportunity(self, creator: str, title: str, thesis: str, unit: str = "B17") -> str:
        self.gov.check(creator, "research", unit, {"title": title})
        oid = "OP-" + uuid.uuid4().hex[:8]
        self.db.x("INSERT INTO opportunities(id,unit,title,stage,thesis,created_by,created_at,updated_at) "
                  "VALUES(?,?,?,?,?,?,?,?)", (oid, unit, title, "DISCOVER", thesis, creator, now(), now()))
        return oid

    def advance(self, actor: str, oid: str, data: dict, approval_id: str | None = None) -> str:
        o = self.db.one("SELECT * FROM opportunities WHERE id=?", (oid,))
        i = STAGES.index(o["stage"])
        if i + 1 >= len(STAGES):
            return o["stage"]
        nxt = STAGES[i + 1]
        d = {**loads(o["data"], {}), **data}
        score = o["score"]
        if nxt == "VALIDATE":
            for k in ("price_vnd", "unit_cost_vnd", "fees_vnd", "expected_cvr"):
                if k not in d:
                    raise ValueError(f"VALIDATE needs {k}")
            margin = d["price_vnd"] - d["unit_cost_vnd"] - d["fees_vnd"]
            d["unit_margin_vnd"] = margin
            d["provenance"] = d.get("provenance", "estimate")
            score = round(margin / max(d["price_vnd"], 1) * 100 * d["expected_cvr"], 3)
            if margin <= 0:
                self.db.x("UPDATE opportunities SET stage='VALIDATE', data=?, score=?, decision='rejected:no_margin', "
                          "updated_at=? WHERE id=?", (dumps(d), score, now(), oid))
                return "VALIDATE"
        if nxt == "PUBLISH":
            if not d.get("compliance_ok"):
                raise ValueError("PUBLISH needs compliance check (D18)")
            u = self.db.one("SELECT status FROM business_units WHERE id=?", (o["unit"],))
            if u["status"] == "blocked":
                raise PermissionError(f"{o['unit']} is blocked: missing connectors")
            self.gov.check(actor, "publish_content", oid, {"title": o["title"]}, approval_id)
        self.db.x("UPDATE opportunities SET stage=?, data=?, score=?, updated_at=? WHERE id=?",
                  (nxt, dumps(d), score, now(), oid))
        return nxt

    def opportunities(self):
        return self.db.q("SELECT * FROM opportunities ORDER BY updated_at DESC")

    # ---------- finance ----------
    def record(self, unit: str, category: str, stage: str, amount_vnd: int, provenance: str, source: str,
               source_ref: str, occurred_at: str, note: str = "") -> bool:
        if provenance not in PROVENANCE or stage not in FIN_STAGE or category not in INCOME | COST:
            raise ValueError("bad finance classification")
        if provenance == "real" and (not source or not source_ref or source.startswith("demo")):
            raise ValueError("real entries need a verifiable source and reference")
        cur = self.db.x("INSERT OR IGNORE INTO fin_entries(unit,category,stage,amount_vnd,provenance,source,source_ref,"
                        "occurred_at,recorded_at,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (unit, category, stage, int(amount_vnd), provenance, source, source_ref, occurred_at, now(), note))
        return cur.rowcount == 1  # False = duplicate (same source+ref), so re-imports are idempotent

    def import_csv(self, path: str, source: str, provenance: str) -> dict:
        """Columns: unit,category,stage,amount_vnd,source_ref,occurred_at[,note]"""
        added = dup = 0
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                ok = self.record(row["unit"], row["category"], row["stage"], int(row["amount_vnd"]), provenance, source,
                                 row["source_ref"], row["occurred_at"], row.get("note", ""))
                added += ok
                dup += not ok
        return {"added": added, "duplicates": dup}

    def pnl(self, unit: str | None = None, provenance: str = "real", include_existing: bool = False) -> dict:
        where = "provenance=?"
        args: list = [provenance]
        if unit:
            where += " AND unit=?"
            args.append(unit)
        elif not include_existing:
            where += " AND unit NOT IN (%s)" % ",".join("?" * len(EXISTING_UNITS))
            args += list(EXISTING_UNITS)
        rows = self.db.q(f"SELECT category, stage, SUM(amount_vnd) s, COUNT(*) n, MAX(recorded_at) last "
                         f"FROM fin_entries WHERE {where} GROUP BY category, stage", tuple(args))
        g = lambda cat, st: sum(r["s"] for r in rows if r["category"] == cat and r["stage"] == st)
        revenue_recognized = g("revenue", "recognized") + g("revenue", "collected")
        cash_in = g("revenue", "collected") + g("commission", "commission_paid")
        commission_pending = g("commission", "commission_pending")
        commission_paid = g("commission", "commission_paid")
        costs = sum(r["s"] for r in rows if r["category"] in COST and r["stage"] in ("recognized", "collected"))
        net = revenue_recognized + commission_paid - costs
        return {"provenance": provenance, "revenue_expected": g("revenue", "expected"),
                "revenue_recognized": revenue_recognized, "cash_collected": cash_in,
                "commission_pending": commission_pending, "commission_paid": commission_paid,
                "total_cost": costs, "net_profit": net, "distributable_profit": max(0, min(net, cash_in - costs)),
                "entries": sum(r["n"] for r in rows), "last_update": max((r["last"] for r in rows), default=None)}
