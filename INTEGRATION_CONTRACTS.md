# Hợp đồng tích hợp (v1)

## C1 - Corporation -> MinMin OS: giao việc AI
- `POST {MMC_OS_URL}/hub/mcp`, JSON-RPC 2.0, `Authorization: Bearer <.hub_token>`, `X-MinMin-Vault: <brain>`, `X-MinMin-Mode: safe`.
- `tools/call minmin_task {op:"add", title:"[MMC <task>] ...", intent, mode:"suggest"|"auto"|"full", route?, chat_id?}`.
- Mặc định `mode: suggest`. Muốn `full` phải có quyền YELLOW đã duyệt cho hành động tương ứng.
- Trả lời bắt đầu bằng `ERROR` = thất bại, Corporation retry có giới hạn rồi đưa vào dead-letter.
- Không cấu hình / 401 / mất kết nối = task BLOCKED + ngoại lệ, không bao giờ giả kết quả.

## C2 - Corporation -> MinMin Office: đọc dữ liệu doanh nghiệp
- `POST {MMC_OFFICE_URL}/mcp`, `Authorization: Bearer <khoá kết nối>` (tạo ở Office > Kết nối MinMin CL, hạn 30 ngày).
- Đọc: `du_an_danh_sach`, `du_an_doc`, `cv_danh_sach`, báo cáo tài chính. Ghi (`cv_tao`) chỉ sau phê duyệt YELLOW.
- Tôn trọng 240 lệnh/phút của Office.

## C3 - Agent DNA -> MinMin OS brain
- `python -m minmincorp export-agents <brain_dir>` ghi `agents/mmc-<id>-<title>.md` (frontmatter type/slug/name/role/tags/mmc_id/mmc_version). Không dùng ký tự gạch dài.

## C4 - Bút toán tài chính thật
- `Business.record(unit, category, stage, amount_vnd, provenance="real", source, source_ref, occurred_at)`; `source_ref` là mã đơn/mã giao dịch gốc, khoá chống trùng (source, source_ref). CSV: `unit,category,stage,amount_vnd,source_ref,occurred_at[,note]`.
