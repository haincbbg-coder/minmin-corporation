# Việc tiếp theo

## Cần chủ sở hữu (không tự làm được bằng quyền hiện có)
1. Tạo repo trống riêng tư `haincbbg-coder/minmin-corporation` (phiên AI không được tạo repo mới) rồi thêm vào dự án. Mã đang ở `/mnt/project-files/minmin-corporation/` kèm git.
2. Trên máy chạy MinMin OS: đặt `MMC_OS_URL`, `MMC_OS_HUB_TOKEN_FILE`, `MMC_OS_BRAIN_DIR` (xem env.example) và chạy `python3 -m minmincorp --state /var/lib/minmin-corporation serve`.
3. Trong MinMin Office: tạo khoá kết nối (Kết nối MinMin CL), đặt `MMC_OFFICE_URL`, `MMC_OFFICE_TOKEN_FILE`.
4. Kết nối ít nhất một kênh bán thật trong MinMin OS/Office (gợi ý B01 Facebook + Pancake vì đã có connector) rồi bật `MMC_CONN_FACEBOOK_PAGES=1`, `MMC_CONN_PANCAKE_POS=1`.
5. Nếu muốn chi tiền thật (quảng cáo): đặt hạn mức ở Command Center. Mặc định 0.

## Tự làm tiếp (giai đoạn 2)
- Nhập bút toán thật từ Office/Pancake tự động (connector đọc báo cáo lãi lỗ, đơn hàng) vào `fin_entries` có mã chứng từ.
- Phòng họp AI: cuộc họp có chương trình, giới hạn lượt, kết luận, người chịu trách nhiệm.
- Software Factory đầu-cuối: yêu cầu -> việc code ở MinMin OS (Claude Code) -> PR -> test -> App Registry.
- Đo chi phí AI thật từ `/usage` của MinMin OS, ghi vào SINK MINCOIN.
- Mở rộng 100 Agent khi có kênh thật hoạt động.
