# Sổ rủi ro
| # | Rủi ro | Mức | Kiểm soát |
|---|---|---|---|
| R1 | Chưa có kết nối tài khoản bán hàng thật nên chưa có doanh thu | Cao | Đơn vị kinh doanh ở trạng thái blocked, báo chủ sở hữu; không giả doanh thu |
| R2 | Loop MinMin OS mặc định `full` có thể thao tác ra ngoài | Cao | Corporation gửi mode safe/suggest; hành động ra ngoài cần YELLOW |
| R3 | Chạy nền liên tục trên gói thuê bao AI cá nhân | Trung bình | Rate limit, max_per_day, khuyến nghị khoá API |
| R4 | Prompt injection từ dữ liệu ngoài | Trung bình | Quyền ép bằng mã, không bằng prompt; dữ liệu ngoài không đổi được policy |
| R5 | Sửa tay DB làm sai số | Trung bình | Chuỗi băm + HMAC + đối chiếu số dư; hỏng thì tự emergency stop |
| R6 | Agent tối ưu KPI cá nhân sai hướng | Trung bình | KPI dựa trên việc đã kiểm độc lập, không tự chấm |
| R7 | Chưa có repo GitHub `minmin-corporation` | Thấp | Mã lưu tại thư mục dự án, chờ chủ tạo repo |
