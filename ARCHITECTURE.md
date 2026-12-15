# Kiến trúc

```
Lớp 4  Kết nối kinh doanh   Facebook, Pancake, TikTok Shop, Shopee, Affiliate, YouTube, web, cổng thu tiền
          ^ (qua connector của MinMin OS / Office, không gọi thẳng)
Lớp 3  MINMIN CORPORATION   Goal Engine, Agent Registry, MINCOIN, Payroll, Governance, Business, Evolution, Command Center
          |  JSON-RPC MCP                       |  JSON-RPC MCP
Lớp 1  MinMin OS /hub/mcp (minmin_task)    Lớp 2  MinMin Office /mcp (du_an_*, cv_*, tài chính)
```

## Module (`minmincorp/`)

| Module | Trách nhiệm |
|---|---|
| `db.py` | SQLite WAL một tệp, schema, giao dịch |
| `governance.py` | Danh mục hành động GREEN/YELLOW/RED (không có trong danh mục = RED), phê duyệt dùng một lần, người đề nghị không tự duyệt, emergency stop, hạn mức tiền thật mặc định 0, rate limit, nhật ký kiểm toán chuỗi băm SHA-256, sổ ngoại lệ |
| `org.py` | 20 phòng ban, 500 ghế = vai trò x trọng tâm, không trùng chức năng |
| `agents.py` | Agent DNA đủ 30 trường, quyền tối thiểu theo phòng, vòng đời tuyển/thử việc/đào tạo/thăng chức/điều chuyển/đình chỉ/chấm dứt có bàn giao và kế thừa tri thức, xuất sang `agents/<slug>.md` của MinMin OS |
| `memory.py` | Bộ nhớ 8 tầng có nguồn, độ tin cậy, phiên bản, phân quyền đọc; giả thuyết bị giới hạn độ tin cậy; tầng 8 chỉ qua kiểm chứng độc lập; xuất Second Brain dạng vault |
| `goals.py` | Goal Tree đủ trường (owner, outcome, deadline, budget, risk, deps, criteria, evidence, progress, stop), Task Queue với máy trạng thái PENDING→READY→RUNNING→REVIEW→VERIFIED→DONE + BLOCKED/FAILED/RETRY/CANCELLED, claim nguyên tử có lease |
| `runtime.py` | Persistent Goal Engine: scheduler theo 10 chế độ, dispatcher, review độc lập, watchdog lease, retry có backoff, circuit breaker, dead-letter, checkpoint, tiếp tục sau khởi động lại |
| `connectors.py` | Client MCP JSON-RPC (JSON và SSE) cho MinMin OS và Office, khoá chỉ từ biến môi trường |
| `ledger.py` | MINCOIN: bút toán kép, chuỗi băm, chữ ký HMAC, không số dư âm, ví đóng băng, chỉ Central Bank phát hành qua phê duyệt |
| `payroll.py` | Lương = cơ bản x hệ số KPI + thưởng; CFO tính, CHRO xác nhận, Kiểm toán D20 đối chiếu lại từng dòng, rồi mới chi |
| `business.py` | 17 đơn vị kinh doanh có tiêu chí mở rộng/dừng, pipeline DISCOVER→REINVEST có cổng thẩm định biên lợi nhuận, tuân thủ, kết nối; sổ tài chính phân loại real/test/estimate/unverified, chống nhập trùng |
| `evolution.py` | Cải tiến chỉ triển khai khi đo được lợi ích, người duyệt độc lập, giữ bản cũ để rollback; mục tiêu bảo vệ (governance, ledger, audit...) không thể đổi; App Registry không phát hành khi chưa có test đạt |
| `pilot.py` | Bổ nhiệm ban điều hành, công ty thử nghiệm 26 Agent qua bài kiểm tra đầu vào, phát hành MINCOIN, KPI theo việc đã kiểm, chạy lương |
| `reports.py` | Báo cáo chủ sở hữu tách tiền thật và dữ liệu thử |
| `server.py`, `ui.html` | Command Center tiếng Việt, API có khoá chủ sở hữu |
