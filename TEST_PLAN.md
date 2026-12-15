# Kế hoạch kiểm thử
- Đơn vị + tích hợp: `tests/test_corporation.py` (pytest), chạy mọi commit.
- Tích hợp mạng: máy chủ HTTP giả lập đúng hợp đồng MCP của MinMin OS/Office; khi có máy thật chạy `connector_probe`.
- Toàn vẹn: phá sổ cái, nhật ký, bảng lương và kiểm phát hiện được.
- Phục hồi: lease hết hạn sau khi khởi động lại, retry, dead-letter, circuit breaker.
- Tải: 2.000 việc với 500 hồ sơ dưới 60 giây.
- Bảo mật: không khoá trả 401, RED chỉ chủ sở hữu, tự duyệt bị chặn, hành động lạ là RED.
