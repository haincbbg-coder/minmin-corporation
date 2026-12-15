"""Owner reports. Every figure states its source and update time, and real vs test data are separate."""
from __future__ import annotations

import time
from pathlib import Path

from .db import now


def _vnd(n) -> str:
    return f"{int(n or 0):,}".replace(",", ".") + " đ"


def _ts(t) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "chưa có dữ liệu"


def owner_report(corp, day: str | None = None) -> dict:
    day = day or time.strftime("%Y-%m-%d")
    b = corp.business
    real = b.pnl(provenance="real")
    test = b.pnl(provenance="test")
    est = b.pnl(provenance="estimate")
    b00 = b.pnl("B00", provenance="real")
    b00_ai = b.pnl("B00", provenance="estimate")
    led = corp.ledger.summary()
    snap = corp.snapshot()
    ag = snap["agents"]
    top = corp.db.q("SELECT agent, achievement FROM kpi_scores ORDER BY achievement DESC LIMIT 5")
    low = corp.db.q("SELECT agent, achievement FROM kpi_scores WHERE achievement < 70 ORDER BY achievement LIMIT 5")
    healed = corp.db.one("SELECT COUNT(*) n FROM task_events WHERE from_state='RETRY' AND to_state='READY' AND at>?",
                         (now() - 86400,))["n"]
    done = corp.db.one("SELECT COUNT(*) n FROM task_events WHERE to_state='DONE' AND at>?", (now() - 86400,))["n"]
    exc = corp.gov.open_exceptions()
    owner_exc = [e for e in exc if e["needs_owner"]]
    red = corp.gov.pending("RED")
    units = corp.db.q("SELECT id, name, status FROM business_units ORDER BY id")
    apps = corp.apps.all()
    L = [f"# Báo cáo chủ sở hữu {day}", "",
         f"_Tạo lúc {_ts(now())}. Nguồn: cơ sở dữ liệu MINMIN CORPORATION (fin_entries, ledger, tasks)._", "",
         "## Tài chính THẬT của công ty AI (chỉ bút toán provenance=real, có chứng từ, không gồm B00)", "",
         f"- Doanh thu ghi nhận: **{_vnd(real['revenue_recognized'])}**",
         f"- Tiền đã thu: {_vnd(real['cash_collected'])}",
         f"- Hoa hồng chờ xác nhận: {_vnd(real['commission_pending'])} | đã nhận: {_vnd(real['commission_paid'])}",
         f"- Tổng chi phí: {_vnd(real['total_cost'])}",
         f"- Lợi nhuận ròng: **{_vnd(real['net_profit'])}** | có thể phân phối: {_vnd(real['distributable_profit'])}",
         f"- Số bút toán: {real['entries']} | cập nhật lần cuối: {_ts(real['last_update'])}", ""]
    if real["entries"] == 0:
        L += ["> Chưa có giao dịch thật nào được ghi nhận. Mọi kênh bán đang chờ kết nối tài khoản thật (xem Ngoại lệ).", ""]
    L += ["## Doanh nghiệp hiện hữu B00 (phiếu thu/chi đã duyệt trong MinMin Office, KHÔNG tính là do AI tạo ra)", "",
          f"- Thu: {_vnd(b00['cash_collected'])} | Chi: {_vnd(b00['total_cost'])} | Chênh lệch: {_vnd(b00['net_profit'])}",
          f"- Số phiếu: {b00['entries']} | cập nhật lần cuối: {_ts(b00['last_update'])}",
          f"- Chi phí AI ước tính theo giá API (MinMin OS /usage, không phải tiền đã trả): {_vnd(b00_ai['total_cost'])}", ""]
    L += ["## Dữ liệu không phải tiền thật (KHÔNG cộng vào lợi nhuận)", "",
          f"- Dữ liệu thử nghiệm: {test['entries']} bút toán, lãi giả định {_vnd(test['net_profit'])}",
          f"- Ước tính: {est['entries']} bút toán", "",
          "## Đơn vị kinh doanh", ""]
    L += [f"- {u['id']} {u['name']}: {u['status']}" for u in units]
    L += ["", "## Nhân sự AI", "",
          f"- Hồ sơ Agent: {sum(ag.values())} (đang làm {ag.get('active', 0)}, thử việc {ag.get('probation', 0)}, "
          f"dự trữ {ag.get('dormant', 0)}, đình chỉ {ag.get('suspended', 0)}, đã thay {ag.get('terminated', 0)})",
          "- Hiệu suất cao: " + (", ".join(f"{r['agent']} {r['achievement']:.0f}%" for r in top) or "chưa có kỳ KPI"),
          "- Cần đào tạo: " + (", ".join(f"{r['agent']} {r['achievement']:.0f}%" for r in low) or "không"), "",
          "## MINCOIN (đơn vị nội bộ, không phải tiền thật)", "",
          f"- Đã phát hành: {led['supply_issued']} MNC | Kho bạc: {led['treasury']} | Ví Agent: {led['wallets_total']} | "
          f"Đã tiêu thụ: {led['consumed']}",
          f"- Toàn vẹn sổ cái: {'hợp lệ' if snap['ledger']['ok'] else 'LỖI'} | Nhật ký kiểm toán: "
          f"{'hợp lệ' if snap['audit']['ok'] else 'LỖI'} ({snap['audit'].get('checked', 0)} dòng)", "",
          "## Vận hành 24 giờ", "",
          f"- Việc hoàn thành: {done} | lỗi tự khắc phục (retry): {healed} | hàng đợi: {snap['tasks']}",
          f"- Ứng dụng nội bộ: {len(apps)} ({', '.join(a['name'] + ' ' + a['version'] + ' ' + a['status'] for a in apps) or 'chưa có'})",
          f"- Chi phí tiền thật: hạn mức {_vnd(snap['real_budget_vnd'][0])}, đã dùng {_vnd(snap['real_budget_vnd'][1])}",
          f"- Emergency stop: {'ĐANG BẬT' if snap['emergency_stop'] else 'tắt'}", "",
          "## Cần chủ sở hữu xử lý", ""]
    L += [f"- [{e['kind']}] {e['detail']}" for e in owner_exc] or ["- Không có"]
    L += [f"- Phê duyệt RED {r['id']}: {r['action']} ({r['requested_by']})" for r in red]
    out = Path(corp.state_dir) / "reports" / f"{day}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return {"ok": True, "path": str(out), "real_net_profit_vnd": real["net_profit"], "owner_exceptions": len(owner_exc)}
