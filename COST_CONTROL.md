# Kiểm soát chi phí
- Chi tiền thật mới: 0 VND cho tới khi chủ sở hữu đặt hạn mức (`POST /api/budget`).
- Corporation tự nó không gọi API trả phí: việc AI chạy trên bộ não chủ sở hữu đã chọn trong MinMin OS (gói thuê bao sẵn có hoặc khoá API chủ đã cấu hình).
- Giới hạn tốc độ giao việc sang OS: `MMC_OS_RATE_PER_MIN` (mặc định 10). Mỗi lịch có `max_per_day`. Lưu ý từ MinMin OS: chạy nền 24/7 trên gói thuê bao cá nhân có rủi ro khoá tài khoản; nên chuyển việc nền sang khoá API khi tải tăng.
- 492/500 ghế ở trạng thái dự trữ, không tiêu tài nguyên. Chỉ kích hoạt khi có việc và ngân sách.
