# Nhật ký quyết định

| Ngày | Quyết định | Lý do |
|---|---|---|
| 2026-12-15 | Corporation là repo/gói riêng, không sửa MinMin OS và Office ở giai đoạn 1 | Directive 04: không phá hệ thống đang chạy; cả hai đã có cổng MCP đủ để tích hợp |
| 2026-12-15 | Python 3 thư viện chuẩn + SQLite WAL, không phụ thuộc ngoài | Cùng ngôn ngữ MinMin OS, cài được mọi nơi, không tốn chi phí, một tệp dữ liệu dễ sao lưu |
| 2026-12-15 | Tích hợp bằng MCP JSON-RPC (OS `/hub/mcp` + `minmin_task`, Office `/mcp`) | Là hợp đồng có kiểm quyền sẵn ở hai nền tảng; không tạo phụ thuộc mã chéo |
| 2026-12-15 | Gửi `X-MinMin-Mode: safe`, `mode: suggest` mặc định | Least privilege; hành động ra ngoài phải qua YELLOW |
| 2026-12-15 | 500 ghế tạo đủ hồ sơ nhưng ở trạng thái `dormant`; chỉ 8 lãnh đạo + 26 thử nghiệm active | Directive 06/29: năng lực 500, không bật hình thức; tránh tiêu tài nguyên |
| 2026-12-15 | Mỗi ghế = vai trò x trọng tâm duy nhất (kiểm bằng test) | Không tạo Agent trùng chức năng |
| 2026-12-15 | Kiểm toán, an ninh, pháp lý báo cáo thẳng chủ sở hữu (manager = None) | Directive 06 |
| 2026-12-15 | Hành động lạ = RED | Fail closed |
| 2026-12-15 | KPI giai đoạn đầu = tỉ lệ việc được giao đã DONE qua review độc lập | Chỉ số đo được thật; không dùng token/số chat |
| 2026-12-15 | Phát hành ban đầu 1.000.000 MNC, ngân sách 20.000 MNC/phòng có người | Đủ trả lương thử nghiệm nhiều kỳ, dễ kiểm |
| 2026-12-15 | Doanh thu chỉ tính bút toán `real` có mã chứng từ | Directive 16/27/31 |
| 2026-12-15 | Command Center dùng http.server + một trang HTML | Không thêm build tool; giao diện lớn đã có ở OS/Office |
| 2026-12-15 | Không tạo được repo GitHub mới từ phiên này -> lưu mã ở thư mục dự án `/mnt/project-files/minmin-corporation` có git cục bộ | Quyền phiên chỉ cho repo đã gắn |
| 2026-12-16 | Phiếu thu/chi Office nhập vào đơn vị B00 riêng, pnl mặc định loại B00 | Directive 16/27: không nhận doanh thu sẵn có của chủ là do AI tạo ra |
| 2026-12-16 | Chỉ nhập phiếu `da_duyet`, lọc lại đúng ngày phiếu | Phiếu chờ duyệt có thể bị từ chối; từ khoá có thể trúng trường khác |
| 2026-12-16 | Chi phí AI từ `/usage` là `estimate` | `cost_est` là giá API quy đổi; gói thuê bao không trả tiền theo lượt |
| 2026-12-16 | CI GitHub là người kiểm thử độc lập của Software Factory; Corporation không tự chạy mã | Tách người làm và người kiểm; không mở bề mặt thực thi mã mới |
| 2026-12-16 | Giới hạn lượt họp cứng 2..40 trong mã | Directive: chống Agent nói vòng lặp |
| 2026-12-16 | Lịch đồng bộ chưa cấu hình thì bỏ qua (skipped), không tạo ngoại lệ mỗi giờ | Tránh làm nhiễu danh sách việc cần chủ xử lý |
| 2026-12-16 | Merge PR của chính mình khi CI xanh | Chủ sở hữu: "cứ tự triển khai mà ko cần xin ý kiến" |
| 2026-12-16 | Nghiên cứu cơ hội giao bộ não MinMin OS ở mode suggest, Corporation chỉ đọc lại kết quả | Dùng bộ não chủ đã chọn, không thêm API LLM riêng, không tốn tiền ngoài ngân sách |
| 2026-12-16 | Đọc kết quả bằng REST `/kanban/task/show` (token toàn quyền) thay vì `minmin_task op=list` | `list` chỉ trả trạng thái, không trả nội dung kết quả |
| 2026-12-16 | Cơ hội không có nguồn http(s) dừng ở RESEARCH (hold) | Directive: không bịa số liệu; số không nguồn là giả thuyết |
| 2026-12-16 | Lịch MONEY tối đa 2 lần/ngày | Tránh dùng quá nhiều lượt gói của chủ |
