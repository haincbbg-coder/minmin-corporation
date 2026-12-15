# Việc tiếp theo

## Cần chủ sở hữu (không tự làm được bằng quyền hiện có)
1. Trên máy chạy MinMin OS: đặt `MMC_OS_URL`, `MMC_OS_HUB_TOKEN_FILE`, `MMC_OS_BRAIN_DIR` (xem env.example) và chạy `python3 -m minmincorp --state /var/lib/minmin-corporation init` rồi `serve`.
2. MinMin Office: tạo khoá kết nối (Kết nối MinMin CL), đặt `MMC_OFFICE_URL`, `MMC_OFFICE_TOKEN_FILE`. Từ đó phiếu thu/chi đã duyệt tự vào B00 mỗi giờ.
3. Tuỳ chọn: token API MinMin OS phạm vi `/usage` (`MMC_OS_API_TOKEN_FILE`) để theo dõi chi phí AI; token GitHub chỉ đọc Checks (`MMC_GITHUB_TOKEN_FILE`) cho Software Factory.
4. Kết nối ít nhất một kênh bán thật (gợi ý B01 Facebook + Pancake) rồi bật `MMC_CONN_FACEBOOK_PAGES=1`, `MMC_CONN_PANCAKE_POS=1`.
5. Nếu muốn chi tiền thật (quảng cáo): đặt hạn mức ở Command Center. Mặc định 0.

Lưu ý: CSDL tạo từ bản 0.1.0 cần chạy lại `init` một lần để thêm lịch `office_finance` và `os_usage` (init không ghi đè dữ liệu cũ).

## Tự làm tiếp (giai đoạn 3)
- Chuỗi MONEY: giao bộ não MinMin OS nghiên cứu cơ hội theo từng đơn vị, chấm margin, chỉ qua cổng VALIDATE khi có số liệu nguồn.
- Nhập đơn hàng Pancake khi kênh được kết nối.
- Mở rộng 100 Agent chỉ khi hàng đợi việc thật vượt sức 34 Agent hiện có.
