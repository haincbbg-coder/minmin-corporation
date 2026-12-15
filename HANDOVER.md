# Bàn giao vận hành

## Cài
```bash
git clone <repo> /opt/minmin-corporation && cd /opt/minmin-corporation
python3 -m minmincorp --state /var/lib/minmin-corporation init
python3 -m minmincorp --state /var/lib/minmin-corporation pilot
cp env.example /etc/minmin-corporation.env   # điền đường dẫn, không commit khoá
sudo cp minmin-corporation.service /etc/systemd/system/ && sudo systemctl enable --now minmin-corporation
```
Hoặc Docker: `docker build -t mmc . && docker run -d -v mmc:/data -p 127.0.0.1:8787:8787 --env-file /etc/minmin-corporation.env mmc`.

## Dùng hằng ngày
- Command Center: http://127.0.0.1:8787, khoá ở `state/owner.token`.
- Báo cáo ngày tự sinh ở `state/reports/`. Mục "Cần chủ sở hữu xử lý" là danh sách việc duy nhất cần đọc.
- Dừng khẩn cấp: nút đỏ, hoặc `python3 -m minmincorp --state ... stop`. Chạy lại: `resume`.
- Sao lưu: một tệp `state/corporation.sqlite3` + `state/ledger.key` (giữ riêng khoá).

## Khôi phục
Khởi động lại là đủ: việc đang chạy dở được watchdog đưa về RETRY và chạy lại. `verify` kiểm sổ cái và nhật ký.
