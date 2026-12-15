# Lịch sử phát hành

## 0.3.0 - 2026-12-16 (Giai đoạn 3: vòng tìm cơ hội doanh thu khép kín)
- Lịch MONEY 2 lần/ngày, xoay vòng B01-B17: giao bộ não MinMin OS (mode suggest, chỉ đọc) nghiên cứu MỘT cơ hội, trả khối JSON có nguồn.
- `os_result` đọc lại kết quả qua `GET /kanban/task/show`; việc chưa xong thì chờ (retry giãn dần), không bịa.
- Cơ hội vào RESEARCH (unverified). Chỉ qua cổng VALIDATE khi đủ số liệu và có ít nhất một nguồn http(s); margin âm bị loại. Không bao giờ ghi thành doanh thu.
- `os_delegate` lưu mã việc MinMin OS; việc bị OS từ chối vì trùng tên không còn được tính là xong.
- `POST /api/money/discover`. 58 test đạt.

## 0.2.0 - 2026-12-16 (Giai đoạn 2: dữ liệu thật và vận hành)
- Nhập phiếu thu/chi ĐÃ DUYỆT từ MinMin Office (`truy_van` bảng vouchers) thành bút toán real của B00, mã chứng từ = mã phiếu, không nhập trùng, cảnh báo khi bị cắt 50 dòng. Lịch mỗi giờ (chế độ MONEY).
- B00 "Doanh nghiệp hiện hữu" báo cáo riêng, KHÔNG cộng vào lợi nhuận công ty AI.
- Chi phí AI từ MinMin OS `GET /usage/summary` ghi dạng ước tính (provenance=estimate), mỗi ngày một lần.
- Phòng họp AI: bắt buộc gắn mục tiêu/việc, giới hạn lượt trong mã, chỉ chủ trì kết luận, mỗi kết luận sinh việc có người chịu trách nhiệm và người kiểm tra; trừ 50 MNC ngân sách phòng.
- Software Factory đầu-cuối: PRD -> Build (MinMin OS) -> cổng CI đọc GitHub check-runs -> App Registry `tested`; phát hành vẫn cần YELLOW.
- Command Center: tab Phòng họp AI, thẻ B00 ở Tài chính, `POST /api/apps` để đặt ứng dụng.
- 52 test đạt.

## 0.1.0 - 2026-12-15 (Giai đoạn 00-08, một phần 09-11)
- Audit MinMin OS 3.24.2 và MinMin Office 0.60, Capability Matrix, hợp đồng tích hợp MCP.
- Persistent Goal Engine: Goal Tree, Task Queue 10 trạng thái, scheduler 10 chế độ, watchdog, retry, circuit breaker, dead-letter, checkpoint, resume.
- Agent Registry 500 DNA, vòng đời nhân sự AI, bộ nhớ 8 tầng, Second Brain, xuất agent sang MinMin OS.
- MINCOIN có chữ ký, ngân sách phòng, lương theo KPI với tách nhiệm CFO/CHRO/Kiểm toán.
- Quản trị GREEN/YELLOW/RED, hạn mức tiền thật 0, emergency stop, nhật ký kiểm toán chuỗi băm.
- 17 đơn vị kinh doanh, pipeline kiếm tiền có cổng, sổ tài chính tách thật/thử.
- Evolution có kiểm chứng + rollback, App Registry.
- Owner Command Center tiếng Việt. Công ty thử nghiệm 34 Agent active. 44 test đạt.
