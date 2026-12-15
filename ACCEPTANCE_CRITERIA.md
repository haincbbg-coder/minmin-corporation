# Tiêu chí nghiệm thu (directive 31) - trạng thái 2026-12-15

Đạt = có mã chạy + test tự động. Một phần = mã có, còn chờ dữ liệu/kết nối thật. Chưa = chưa làm.

| # | Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|---|
| 1 | Tích hợp MinMin OS | Đạt (hợp đồng), chờ cấu hình máy thật | test_delegate_to_minmin_os_and_read_office (HTTP thật tới hub giả lập đúng hợp đồng) |
| 2 | Tích hợp MinMin Office | Đạt (đọc), chờ khoá thật | cùng test, office_sync |
| 3 | Goal Engine thực tế | Đạt | test_goal_tree_rollup, runtime.tick |
| 4 | Persistent Runtime | Đạt | run_forever, test_stale_lease_recovered_after_crash |
| 5 | 500 hồ sơ riêng biệt | Đạt | test_500_distinct_agent_profiles |
| 6 | Danh tính + bộ nhớ riêng | Đạt | test_memory_acl_provenance_and_verification |
| 7 | Second Brain | Đạt | export_second_brain |
| 8 | Phối hợp | Một phần | bảng messages, giao việc/review chéo; họp AI chưa có |
| 9 | Tự lập kế hoạch | Một phần | Việc AI chạy ở MinMin OS khi đã kết nối |
| 10 | Giao việc + kiểm chéo | Đạt | test_task_state_machine_and_independent_review |
| 11 | KPI | Đạt | test_pilot_and_work_based_payroll |
| 12 | MINCOIN + ví | Đạt | test_ledger_integrity_and_rules, test_ledger_signature_tamper |
| 13 | Trả lương Agent | Đạt | test_payroll_separation_of_duties |
| 14 | Tuyển dụng + thay thế | Đạt | test_hire_probation_terminate_with_handover |
| 15 | Tự phát triển phần mềm | Một phần | App Registry + giao việc code qua MinMin OS; chưa có quy trình build tự động đầu-cuối |
| 16 | Tự sửa lỗi | Đạt | test_retry_then_dead_letter, test_circuit_breaker |
| 17 | Cải tiến dựa trên kiểm thử | Đạt | test_evolution_needs_measured_gain... |
| 18 | Lịch + sự kiện | Đạt (lịch), sự kiện qua OS webhook | test_scheduler_respects_modes_and_owners |
| 19 | Tiếp tục sau khởi động lại | Đạt | test_stale_lease_recovered_after_crash |
| 20 | Kiểm soát chi phí | Đạt | hạn mức 0, test_red_needs_owner_and_real_budget_zero |
| 21 | Kiểm soát quyền | Đạt | test_yellow_needs_other_agent_approval, test_inactive_agent_cannot_act |
| 22 | Kiểm toán độc lập | Đạt | test_audit_chain_detects_tampering, test_payroll_audit_catches_tampered_line |
| 23 | Emergency Stop | Đạt | test_emergency_stop_blocks_everything_until_owner |
| 24 | Quy trình kinh doanh hoàn chỉnh | Một phần | pipeline có cổng (test_opportunity_pipeline_gates); chưa chạy với kênh thật |
| 25 | Kết nối dữ liệu thật | Chưa | Cần tài khoản/khoá của chủ sở hữu |
| 26 | Báo cáo tài chính đối soát được | Đạt (cơ chế) | test_finance_real_vs_test_and_reconcilable |
| 27 | Owner Command Center | Đạt | test_command_center_auth_and_api |
| 28 | Tài liệu cài đặt vận hành | Đạt | README, HANDOVER, env.example, Dockerfile, systemd |
| 29 | Bộ kiểm thử | Đạt | 44 test |
| 30 | Bằng chứng nghiệm thu | Đạt | TEST_REPORT.md |

**Lợi nhuận thật: 0 đ.** Chưa có giao dịch thật vì chưa có kết nối bán hàng nào được cấp (xem NEXT_ACTION.md).
