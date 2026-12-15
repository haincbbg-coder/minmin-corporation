"""Command line: python -m minmincorp <command>."""
from __future__ import annotations

import argparse
import json
import os
import sys

from .runtime import Corporation


def main(argv=None):
    ap = argparse.ArgumentParser(prog="minmincorp", description="MINMIN CORPORATION runtime")
    ap.add_argument("--state", default=os.environ.get("MMC_STATE_DIR", "state"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="tạo 20 phòng ban, 500 hồ sơ Agent, mục tiêu gốc, lịch chạy")
    t = sub.add_parser("tick", help="chạy một vòng: lịch, watchdog, hàng đợi")
    t.add_argument("-n", type=int, default=1)
    r = sub.add_parser("run", help="runtime liên tục (scheduler + watchdog)")
    r.add_argument("--interval", type=float, default=30)
    s = sub.add_parser("serve", help="Command Center + runtime")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8787)
    s.add_argument("--no-runtime", action="store_true")
    sub.add_parser("status", help="ảnh chụp trạng thái")
    sub.add_parser("report", help="viết báo cáo chủ sở hữu")
    sub.add_parser("verify", help="kiểm toàn vẹn sổ cái và nhật ký kiểm toán")
    st = sub.add_parser("stop", help="dừng khẩn cấp")
    st.add_argument("--reason", default="chủ sở hữu dừng từ dòng lệnh")
    sub.add_parser("resume", help="chủ sở hữu gỡ dừng khẩn cấp")
    c = sub.add_parser("checkpoint")
    c.add_argument("--label", default="manual")
    sub.add_parser("pilot", help="khởi động công ty thử nghiệm 26 Agent + kinh tế MINCOIN")
    pr = sub.add_parser("payroll", help="tính, xác nhận, kiểm toán, chi lương MINCOIN theo KPI công việc")
    pr.add_argument("period", help="YYYY-MM")
    a = sub.add_parser("export-agents", help="ghi Agent đang làm thành agents/<slug>.md trong brain MinMin OS")
    a.add_argument("brain_dir")
    args = ap.parse_args(argv)
    corp = Corporation(args.state)
    out: object
    if args.cmd == "init":
        out = corp.init()
        corp.checkpoint("init")
    elif args.cmd == "tick":
        out = [corp.tick() for _ in range(args.n)]
    elif args.cmd == "run":
        corp.run_forever(interval=args.interval)
        out = {"stopped": True}
    elif args.cmd == "serve":
        from .server import serve
        serve(corp, args.host, args.port, with_runtime=not args.no_runtime)
        return
    elif args.cmd == "status":
        out = corp.snapshot()
    elif args.cmd == "report":
        from .reports import owner_report
        out = owner_report(corp)
    elif args.cmd == "verify":
        out = {"ledger": corp.ledger.verify(), "audit": corp.gov.verify_audit()}
    elif args.cmd == "stop":
        corp.gov.emergency_stop("OWNER", args.reason)
        out = {"stopped": True}
    elif args.cmd == "resume":
        corp.gov.resume("OWNER")
        out = {"stopped": False}
    elif args.cmd == "checkpoint":
        out = corp.checkpoint(args.label)
    elif args.cmd == "pilot":
        import time
        from . import pilot
        out = {"pilot": pilot.launch_pilot(corp), "economy": pilot.bootstrap_economy(corp, time.strftime("%Y-%m"))}
        corp.checkpoint("pilot")
    elif args.cmd == "payroll":
        from . import pilot
        out = {"scored": pilot.score_from_work(corp, args.period), "payroll": pilot.run_payroll(corp, args.period)}
        corp.checkpoint(f"payroll_{args.period}")
    elif args.cmd == "export-agents":
        ids = [r["id"] for r in corp.db.q("SELECT id FROM agents WHERE status='active'")]
        out = [str(corp.agents.export_os_agent(i, args.brain_dir)) for i in ids]
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2, default=str)
    print()


if __name__ == "__main__":
    main()
