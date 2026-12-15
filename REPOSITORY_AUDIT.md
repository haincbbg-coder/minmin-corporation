# Audit hai repository (2026-12-15)

Đọc trên bản clone nông `main`. Không sửa gì ở hai repo.

## MinMin OS - `haincbbg-coder/minmin-cd` (v3.24.2, commit 9c47c6f)
- Python FastAPI một máy chủ, dashboard JS thuần, vault markdown làm Second Brain, 577 tệp trong `server/`.
- 11 bộ não AI hoán đổi (Claude Code, Codex, Grok, Antigravity, OpenRouter, API...). Mọi bộ não dùng chung bộ tool qua **MCP Hub** (`server/mcp_hub.py`, `POST /hub/mcp`, Bearer `STATE_DIR/.hub_token`, chỉ nhận từ máy này; brain chọn bằng header `X-MinMin-Vault`, quyền trần bằng `X-MinMin-Mode`).
- Đã có thật: Kanban (`tasks.py`, `task_store.py`, SQLite), loop, reminder/cron, webhook, workflow, Teams, self-learning (`learn.py`), incident desk, sentinel, usage tracking, ba mức quyền `readonly/safe/full` ép bằng mã (`mcp_catalog.allowed()`), plugin Python, gói store.
- Tool tích hợp chính: `minmin_task` (op add/list/answer/accept/fix, mode suggest/auto/full, route auto|wf:<slug>), `minmin_schedule`, `minmin_team`, `minmin_goal`.
- Agent là tệp `<brain>/agents/<slug>.md` có frontmatter `type: agent, slug, name, role, tags`.
- Quy ước dev: PR thêm `changelog.d/<slug>.md`, không sửa VERSION; CI xanh mới merge.
- Rủi ro cần lưu ý: chế độ loop mặc định `full` (thao tác ra ngoài không hỏi). Corporation vì vậy luôn gửi `X-MinMin-Mode: safe` và `mode: suggest` mặc định.

## MinMin Office - `haincbbg-coder/minmin-office` (v0.60.x, commit ccf37a9)
- TypeScript (Hono server + Vite/React), SQLite, 193 tuyến API, rất nhiều test `.app.test.ts`.
- Đã có thật: HRM, chấm công, lương người (luật VN 2026), KPI/OKR, dự án/công việc, quy trình duyệt, CRM, kho, công nợ, lãi lỗ, kết nối 43 nền tảng (Pancake, KiotViet, Shopee/TikTok qua file hoặc API sau khi sàn duyệt, Casso/SePay, Facebook/TikTok Ads), chuỗi kiểm toán, sao lưu.
- Cổng MCP cho AI bên ngoài: `POST /mcp`, Bearer khoá kết nối lưu băm, hạn 30 ngày, phạm vi lương tách riêng, 240 lệnh/phút, ghi qua cùng luật như `/api/action`. Tool: `workMcp` (du_an_*, cv_*), `payMcp` (lương, thuế), `crmMcp`, `bpaMcp`, `buMcp`, `deskMcp`.
- README tự ghi "chưa có tháng dùng thật" cho bản 0.20-0.24: coi các phân hệ là chạy được nhưng chưa kiểm chứng với dữ liệu thật dài hạn.

## Kết luận
Hai nền tảng đã có runtime AI và ERP thật. Thứ còn thiếu là lớp "công ty AI": nhân sự AI có danh tính, kinh tế nội bộ, lương Agent tách khỏi lương người, quản trị phê duyệt nhiều cấp, mục tiêu bền, danh mục kinh doanh có P&L tách thật/thử. Đó là phạm vi của repo này.
