# MINMIN CORPORATION

Lớp điều hành công ty AI tự trị chạy trên hai nền tảng có sẵn của chủ sở hữu:

- **MinMin OS** (`haincbbg-coder/minmin-cd`): bộ não AI, Kanban, workflow, MCP Hub. Corporation giao việc AI thật qua tool `minmin_task`.
- **MinMin Office** (`haincbbg-coder/minmin-office`): quản trị doanh nghiệp, dự án, tài chính, lương người thật. Corporation đọc qua cổng MCP `/mcp`.

Corporation **không làm lại** những gì hai nền tảng đã có. Nó thêm phần còn thiếu: Goal Engine bền, 500 hồ sơ Agent có DNA, bộ nhớ 8 tầng, kinh tế MINCOIN, lương Agent theo KPI, quản trị GREEN/YELLOW/RED, kiểm toán độc lập, danh mục 17 đơn vị kinh doanh và Owner Command Center.

## Chạy nhanh

```bash
python3 -m minmincorp --state state init      # 20 phòng ban, 500 hồ sơ, 8 lãnh đạo active, mục tiêu gốc, lịch chạy
python3 -m minmincorp --state state pilot     # công ty thử nghiệm 26 Agent + phát hành MINCOIN ban đầu
python3 -m minmincorp --state state serve     # Command Center http://127.0.0.1:8787 + runtime liên tục
python3 -m minmincorp --state state report    # báo cáo chủ sở hữu (state/reports/YYYY-MM-DD.md)
python3 -m minmincorp --state state stop      # dừng khẩn cấp; resume để chạy lại
python -m pytest -q                            # 44 kiểm thử
```

Chỉ cần Python 3.11+ (thư viện chuẩn). Kết nối MinMin OS / Office cấu hình bằng biến môi trường, xem `env.example`.

## Tài liệu

| Tệp | Nội dung |
|---|---|
| ARCHITECTURE.md | Kiến trúc 4 lớp, module, luồng dữ liệu |
| REPOSITORY_AUDIT.md, CAPABILITY_MATRIX.md | Audit hai repo, ma trận REUSE/EXTEND/INTEGRATE/BUILD |
| INTEGRATION_CONTRACTS.md | Hợp đồng gọi MinMin OS và Office |
| ACCEPTANCE_CRITERIA.md | 30 tiêu chí nghiệm thu và trạng thái có bằng chứng |
| SECURITY_POLICY.md, APPROVAL_POLICY.md, MINCOIN_POLICY.md, FINANCIAL_POLICY.md, COST_CONTROL.md | Chính sách thực thi bằng mã |
| DECISION_LOG.md, RISK_REGISTER.md, TEST_REPORT.md, RELEASE_HISTORY.md | Nhật ký |
| PROJECT_STATE.json, TASK_QUEUE.json, NEXT_ACTION.md, HANDOVER.md | Trạng thái để phiên sau tiếp tục |
