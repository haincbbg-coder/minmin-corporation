# Capability Matrix

| Năng lực | Nguồn | Phân loại | Ghi chú |
|---|---|---|---|
| Chạy AI, chọn mô hình, 11 bộ não | OS `engine.py`, `claude_cli.py` | REUSE | Corporation chỉ giao việc qua `minmin_task` |
| Model Router theo độ khó/chi phí | OS `model_router.py` | REUSE + EXTEND | Corporation gắn `model_tier` cho từng Agent; OS chọn mô hình thật |
| Kanban / hàng đợi việc AI | OS `tasks.py` | INTEGRATE | Corporation có Task Queue riêng cho việc công ty, việc AI chạy ở Kanban OS |
| Workflow, Teams, loop, reminder | OS | REUSE | Route `wf:<slug>` |
| Second Brain, memory, wiki | OS vault | EXTEND | Corporation có 8 tầng + ACL, xuất vault cùng định dạng |
| MCP Hub, plugin, quyền 3 mức | OS `mcp_hub.py` | REUSE | Gọi với mode `safe` |
| Self-learning, incident, sentinel | OS | REUSE | Corporation thêm self-healing cho việc của nó |
| HRM, lương người, chấm công | Office | REUSE (không đụng) | Lương Agent tách hẳn (directive 13) |
| Dự án, công việc, duyệt | Office `workMcp` | INTEGRATE | Đọc dự án qua `du_an_danh_sach`; ghi `cv_tao` cần YELLOW |
| Tài chính, lãi lỗ, đối soát sàn | Office | INTEGRATE | Nguồn số thật; Corporation nhập bút toán real có mã chứng từ |
| Kết nối Pancake, Ads, sàn, ngân hàng | Office / OS | REUSE | Không xây connector trùng |
| Agent Registry 500 DNA | - | BUILD | `agents.py`, `org.py` |
| Goal Engine bền, Goal Tree | OS `minmin_goal` chỉ theo một mục tiêu chat | BUILD | `goals.py`, `runtime.py` |
| MINCOIN, ví, ngân sách phòng | - | BUILD | `ledger.py` |
| Lương Agent theo KPI | - | BUILD | `payroll.py` |
| GREEN/YELLOW/RED, emergency stop, hạn mức tiền thật | - | BUILD | `governance.py` |
| Danh mục kinh doanh B01-B17, pipeline kiếm tiền | - | BUILD | `business.py` |
| Evolution có kiểm chứng, App Registry | OS có improvement_* cho skill | BUILD (mức công ty) | `evolution.py` |
| Owner Command Center | OS dashboard, Office UI | BUILD (gọn) | `server.py` |
| Gemini CLI | OS đã gỡ ở 0.50 | DEPRECATE | Không dùng |
