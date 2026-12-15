# Báo cáo kiểm thử

Chạy: `python -m pytest -q -rA` ngày 2026-12-15 17:42 UTC, Python 3.13.18.

```
tests/test_corporation.py::test_500_distinct_agent_profiles
tests/test_corporation.py::test_only_executives_start_active
tests/test_corporation.py::test_red_needs_owner_and_real_budget_zero
tests/test_corporation.py::test_yellow_needs_other_agent_approval
tests/test_corporation.py::test_unknown_action_fails_closed
tests/test_corporation.py::test_emergency_stop_blocks_everything_until_owner
tests/test_corporation.py::test_audit_chain_detects_tampering
tests/test_corporation.py::test_inactive_agent_cannot_act
tests/test_corporation.py::test_ledger_integrity_and_rules
tests/test_corporation.py::test_ledger_signature_tamper
tests/test_corporation.py::test_kpi_coefficient_table[10-0.3]
tests/test_corporation.py::test_kpi_coefficient_table[49.9-0.3]
tests/test_corporation.py::test_kpi_coefficient_table[50-0.6]
tests/test_corporation.py::test_kpi_coefficient_table[69-0.6]
tests/test_corporation.py::test_kpi_coefficient_table[70-0.8]
tests/test_corporation.py::test_kpi_coefficient_table[89-0.8]
tests/test_corporation.py::test_kpi_coefficient_table[90-1.0]
tests/test_corporation.py::test_kpi_coefficient_table[100-1.0]
tests/test_corporation.py::test_kpi_coefficient_table[101-1.2]
tests/test_corporation.py::test_kpi_coefficient_table[120-1.2]
tests/test_corporation.py::test_kpi_coefficient_table[121-1.5]
tests/test_corporation.py::test_payroll_separation_of_duties
tests/test_corporation.py::test_payroll_audit_catches_tampered_line
tests/test_corporation.py::test_hire_probation_terminate_with_handover
tests/test_corporation.py::test_memory_acl_provenance_and_verification
tests/test_corporation.py::test_task_state_machine_and_independent_review
tests/test_corporation.py::test_dependencies
tests/test_corporation.py::test_retry_then_dead_letter
tests/test_corporation.py::test_stale_lease_recovered_after_crash
tests/test_corporation.py::test_circuit_breaker
tests/test_corporation.py::test_scheduler_respects_modes_and_owners
tests/test_corporation.py::test_goal_tree_rollup
tests/test_corporation.py::test_delegate_to_minmin_os_and_read_office
tests/test_corporation.py::test_bad_token_blocks_and_reports
tests/test_corporation.py::test_unconfigured_connector_blocks_not_fakes
tests/test_corporation.py::test_export_agent_to_minmin_os_format
tests/test_corporation.py::test_finance_real_vs_test_and_reconcilable
tests/test_corporation.py::test_opportunity_pipeline_gates
tests/test_corporation.py::test_evolution_needs_measured_gain_independent_review_and_rolls_back
tests/test_corporation.py::test_app_registry_refuses_untested_release
tests/test_corporation.py::test_pilot_and_work_based_payroll
tests/test_corporation.py::test_owner_report_labels_sources
tests/test_corporation.py::test_command_center_auth_and_api
tests/test_corporation.py::test_load_500_agents_many_tasks
44 passed in 7.19s
```

## Chạy đầu-cuối trên dữ liệu thật của hệ thống (không mock)

- `init`: 500 hồ sơ, 20 phòng ban, 8 lãnh đạo active.
- `pilot`: 26 Agent qua bài kiểm tra đầu vào, tuyển qua phê duyệt YELLOW (CEO đề nghị, CHRO duyệt); phát hành 1.000.000 MNC (CFO đề nghị, Kiểm toán D20 duyệt); cấp ngân sách cho phòng có người.
- `tick` x2: 8 việc lịch chạy đến DONE, mỗi việc do Agent phụ trách làm và Agent khác review.
- `payroll`: 6 Agent có KPI từ việc đã kiểm, CFO tính, CHRO xác nhận, D20 kiểm toán, CEO duyệt chi: 12.200 MNC.
- `verify`: sổ cái 27 giao dịch hợp lệ, nhật ký kiểm toán 186 dòng hợp lệ.
- Command Center: không khoá trả 401, có khoá trả số liệu thật (34 active, 466 dormant).

## Chưa kiểm được
- Gọi MinMin OS và Office thật: phiên phát triển không có máy chủ của chủ sở hữu; đã kiểm bằng máy chủ HTTP giả lập đúng hợp đồng đọc từ mã nguồn.
- Giao dịch kinh doanh thật: chưa có kết nối.
