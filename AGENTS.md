# MINMIN CORPORATION - hướng dẫn cho phiên Claude Code

Đọc trước khi làm: `PROJECT_STATE.json`, `TASK_QUEUE.json`, `NEXT_ACTION.md`, `DECISION_LOG.md`. Không lập lại kế hoạch từ đầu.

- Chủ sở hữu ủy quyền toàn bộ quyết định kỹ thuật (xem AUTONOMOUS_DIRECTIVE.md). Ghi quyết định quan trọng vào DECISION_LOG.md, chỉ báo kết quả và trở ngại thật.
- Không sửa `haincbbg-coder/minmin-cd` hay `minmin-office` trừ khi cần, và khi cần thì làm trên nhánh riêng theo quy ước của repo đó (OS: `docs/quy-uoc-dev.md`).
- Thư viện chuẩn Python, không thêm phụ thuộc nếu không có lý do ghi vào DECISION_LOG.
- Mọi hành động có rủi ro phải qua `Governance.check`. Không nới `ACTION_LEVELS`, `PROTECTED_PREFIXES`, hạn mức tiền thật.
- Không tạo số liệu giả. Dữ liệu thử dùng `provenance="test"`.
- Không dùng ký tự gạch dài (em dash) trong văn bản xuất ra MinMin OS.
- Chạy `python -m pytest -q` trước khi commit; cập nhật TEST_REPORT.md, RELEASE_HISTORY.md, TASK_QUEUE.json, NEXT_ACTION.md sau mỗi giai đoạn.
