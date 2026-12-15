# Việc tiếp theo

## Cần chủ sở hữu (không tự làm được bằng quyền hiện có)
1. Trên máy chạy MinMin OS: đặt `MMC_OS_URL`, `MMC_OS_HUB_TOKEN_FILE`, `MMC_OS_BRAIN_DIR` (xem env.example) và chạy `python3 -m minmincorp --state /var/lib/minmin-corporation init` rồi `serve`.
2. MinMin Office: tạo khoá kết nối (Kết nối MinMin CL), đặt `MMC_OFFICE_URL`, `MMC_OFFICE_TOKEN_FILE`. Từ đó phiếu thu/chi đã duyệt tự vào B00 mỗi giờ.
3. Token API MinMin OS loại toàn quyền (`MMC_OS_API_TOKEN_FILE`): cần để đọc lại kết quả nghiên cứu cơ hội và chi phí AI. Bật "AI tự vận hành" ở Bảng việc của brain đó, nếu không việc giao sang chỉ nằm chờ. Tuỳ chọn: token GitHub chỉ đọc Checks (`MMC_GITHUB_TOKEN_FILE`) cho Software Factory.
4. Kết nối ít nhất một kênh bán thật (gợi ý B01 Facebook + Pancake) rồi bật `MMC_CONN_FACEBOOK_PAGES=1`, `MMC_CONN_PANCAKE_POS=1`.
5. Nếu muốn chi tiền thật (quảng cáo): đặt hạn mức ở Command Center. Mặc định 0.

Lưu ý: CSDL tạo từ bản 0.1.0 cần chạy lại `init` một lần để thêm lịch `office_finance` và `os_usage` (init không ghi đè dữ liệu cũ).

## Tự làm tiếp (giai đoạn 4)
- Bước PLAN cho cơ hội đã qua VALIDATE: phòng họp AI chọn 1 cơ hội/tuần, sinh kế hoạch thử 7 ngày (chưa chi tiền thật).
- Nhập đơn hàng Pancake khi kênh được kết nối.
- Mở rộng 100 Agent chỉ khi hàng đợi việc thật vượt sức 34 Agent hiện có.
