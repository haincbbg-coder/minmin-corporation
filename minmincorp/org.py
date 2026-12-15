"""Organisation design: 20 departments, 500 seats, each seat a distinct role x focus.

A seat becomes an Agent DNA record (see agents.py). Seats start `dormant`: capacity exists,
nothing pretends to work. Agents are activated in phases when there is real work and budget.
"""
from __future__ import annotations

# (code, id, name, mission, headcount, kpi_kind, independent_reporting)
DEPARTMENTS = [
    (1, "D01", "Ban điều hành", "Điều hành công ty, phân bổ nguồn lực, chịu trách nhiệm lợi nhuận", 8, "value", 0),
    (2, "D02", "Chiến lược và phát triển kinh doanh", "Tìm và thẩm định mô hình kinh doanh mới", 12, "value", 0),
    (3, "D03", "Nhân sự AI", "Tuyển dụng, đào tạo, đánh giá, thay thế Agent", 15, "value", 0),
    (4, "D04", "Nghiên cứu thị trường", "Xu hướng, đối thủ, nhu cầu khách hàng Việt Nam", 25, "value", 0),
    (5, "D05", "Nghiên cứu sản phẩm", "Chọn sản phẩm, giá vốn, biên lợi nhuận, nguồn hàng", 30, "value", 0),
    (6, "D06", "Kinh doanh Facebook", "Bán hàng qua Fanpage, Messenger, Facebook Shop", 40, "value", 0),
    (7, "D07", "Kinh doanh TikTok", "TikTok Shop, video bán hàng, livestream", 40, "value", 0),
    (8, "D08", "Kinh doanh Shopee", "Gian hàng Shopee, tối ưu listing, chương trình sàn", 35, "value", 0),
    (9, "D09", "Affiliate Marketing", "Tiếp thị liên kết TikTok, Shopee, Facebook, YouTube, website", 45, "value", 0),
    (10, "D10", "Content Marketing", "Chiến lược và sản xuất nội dung đa kênh", 45, "value", 0),
    (11, "D11", "AI Creative Studio", "Hình ảnh, video, giọng đọc, nhạc, thiết kế thời trang", 35, "value", 0),
    (12, "D12", "Performance Marketing", "Quảng cáo trả phí, tối ưu chuyển đổi và ROAS", 30, "value", 0),
    (13, "D13", "Chăm sóc khách hàng", "Tư vấn, chốt đơn, hậu mãi, xử lý khiếu nại", 30, "value", 0),
    (14, "D14", "Vận hành và Logistics", "Đơn hàng, kho, vận chuyển, hoàn hàng, COD", 20, "value", 0),
    (15, "D15", "Tài chính và kế toán", "Doanh thu, chi phí, đối soát, P&L, MINCOIN, lương Agent", 20, "value", 0),
    (16, "D16", "Công nghệ và Automation", "Software Factory, tích hợp, tự động hoá", 25, "value", 0),
    (17, "D17", "Dữ liệu và Business Intelligence", "Kho dữ liệu, chỉ số, dự báo, báo cáo", 15, "value", 0),
    (18, "D18", "Pháp lý và tuân thủ", "Chính sách nền tảng, bản quyền, quảng cáo, thuế", 10, "control", 1),
    (19, "D19", "An ninh và bảo mật", "Quyền truy cập, bí mật, chống prompt injection, sự cố", 10, "control", 1),
    (20, "D20", "Kiểm toán và quản lý chất lượng", "Kiểm toán độc lập tài chính, lương, chất lượng", 10, "control", 1),
]

EXECUTIVES = [
    ("EXE-COS", "AI Chief of Staff", "Điều phối ban điều hành, tổng hợp báo cáo chủ sở hữu, theo dõi thực thi quyết định"),
    ("EXE-CEO", "AI CEO", "Điều hành toàn công ty, đặt mục tiêu, phân bổ nguồn lực, dừng hoạt động lỗ"),
    ("EXE-COO", "AI COO", "Vận hành hằng ngày, quy trình, năng suất các phòng ban"),
    ("EXE-CFO", "AI CFO", "Tài chính, P&L, dòng tiền, MINCOIN, tính lương Agent"),
    ("EXE-CTO", "AI CTO", "Công nghệ, Software Factory, kiến trúc, độ tin cậy hệ thống"),
    ("EXE-CMO", "AI CMO", "Thương hiệu, nội dung, quảng cáo, tăng trưởng"),
    ("EXE-CHRO", "AI CHRO", "Nhân sự AI, KPI, đào tạo, tuyển dụng, thay thế"),
    ("EXE-CSO", "AI CSO", "Chiến lược, danh mục kinh doanh, cơ hội mới"),
]

# Department head title, role families, focus axis. Seats = role family x focus, in order.
# role family: (title, specialty, skills, kpis)
ROLES: dict[str, dict] = {
    "D02": {"head": "Giám đốc Chiến lược", "focus": ["thời trang nữ", "hàng tiêu dùng", "sản phẩm số", "phần mềm/SaaS", "dịch vụ AI", "thương hiệu riêng"],
            "roles": [("Chuyên viên thẩm định mô hình", "đánh giá unit economics và rủi ro", ["market-sizing", "unit-economics"], ["opportunities_validated", "validation_accuracy"]),
                      ("Chuyên viên phát triển đối tác", "nguồn hàng, nhà cung cấp, đối tác affiliate", ["partner-sourcing"], ["qualified_partners"])]},
    "D03": {"head": "Trưởng phòng Nhân sự AI", "focus": ["kinh doanh", "sáng tạo", "công nghệ", "tài chính", "kiểm soát"],
            "roles": [("Chuyên viên tuyển dụng Agent", "thiết kế DNA và bài kiểm tra đầu vào", ["agent-design", "eval-design"], ["time_to_productive", "probation_pass_rate"]),
                      ("Chuyên viên đào tạo Agent", "biến kinh nghiệm thành skill và playbook", ["skill-authoring"], ["skills_published", "post_training_kpi_gain"]),
                      ("Chuyên viên đánh giá hiệu suất", "chấm KPI có bằng chứng", ["kpi-scoring"], ["scoring_disputes", "evidence_coverage"])]},
    "D04": {"head": "Trưởng phòng Nghiên cứu thị trường", "focus": ["thời trang nữ công sở", "thời trang nữ dạo phố", "đồ ngủ và đồ mặc nhà", "phụ kiện", "mỹ phẩm", "đồ gia dụng", "mẹ và bé", "sản phẩm số"],
            "roles": [("Nhà phân tích xu hướng", "xu hướng tìm kiếm và mạng xã hội", ["trend-research"], ["trend_hit_rate"]),
                      ("Nhà phân tích đối thủ", "giá, nội dung, quảng cáo đối thủ", ["competitor-teardown"], ["insights_adopted"]),
                      ("Nhà phân tích khách hàng", "chân dung và hành vi người mua", ["persona-research"], ["persona_accuracy"])]},
    "D05": {"head": "Trưởng phòng Nghiên cứu sản phẩm", "focus": ["váy đầm", "áo kiểu", "quần", "set bộ", "đồ ngủ", "túi ví", "trang sức", "giày dép", "mỹ phẩm", "gia dụng"],
            "roles": [("Chuyên viên chọn sản phẩm", "chấm điểm sản phẩm thắng", ["product-scoring"], ["winning_product_rate"]),
                      ("Chuyên viên giá vốn và biên lợi nhuận", "giá vốn, phí sàn, ship, hoàn", ["costing"], ["margin_forecast_error"]),
                      ("Chuyên viên nguồn hàng", "xưởng, nhà cung cấp, MOQ", ["sourcing"], ["supplier_quality"])]},
    "D06": {"head": "Trưởng phòng Kinh doanh Facebook", "focus": ["fanpage công sở", "fanpage dạo phố", "fanpage đồ ngủ", "fanpage phụ kiện", "group cộng đồng", "Facebook Shop", "Messenger", "livestream Facebook"],
            "roles": [("Quản lý kênh", "kế hoạch bán hàng của kênh", ["channel-ops"], ["revenue_vnd", "profit_vnd"]),
                      ("Biên tập viên nội dung bán hàng", "bài đăng, album, caption", ["content-factory"], ["engagement_rate", "orders_from_posts"]),
                      ("Chuyên viên chốt đơn", "tư vấn inbox và bình luận", ["sales-chat"], ["close_rate"]),
                      ("Chuyên viên tăng trưởng cộng đồng", "tăng người theo dõi thật", ["community"], ["organic_followers"]),
                      ("Chuyên viên phân tích kênh", "số liệu kênh hằng ngày", ["bao-cao-ngay"], ["report_accuracy"])]},
    "D07": {"head": "Trưởng phòng Kinh doanh TikTok", "focus": ["TikTok Shop công sở", "TikTok Shop dạo phố", "TikTok Shop đồ ngủ", "TikTok Shop phụ kiện", "kênh review", "kênh xu hướng", "livestream", "TikTok Ads"],
            "roles": [("Quản lý kênh", "kế hoạch bán hàng của kênh", ["channel-ops"], ["revenue_vnd", "profit_vnd"]),
                      ("Biên kịch video ngắn", "kịch bản hook 3 giây", ["script-writing"], ["avg_watch_time"]),
                      ("Chuyên viên sản xuất video", "dựng, phụ đề, nhạc hợp lệ", ["video-edit"], ["videos_published", "qc_pass_rate"]),
                      ("Chuyên viên livestream", "kịch bản và vận hành live", ["livestream"], ["live_gmv"]),
                      ("Chuyên viên phân tích kênh", "số liệu kênh hằng ngày", ["bao-cao-ngay"], ["report_accuracy"])]},
    "D08": {"head": "Trưởng phòng Kinh doanh Shopee", "focus": ["gian hàng công sở", "gian hàng dạo phố", "gian hàng đồ ngủ", "gian hàng phụ kiện", "Shopee Mall", "Shopee Live", "Shopee Ads"],
            "roles": [("Quản lý gian hàng", "kế hoạch bán hàng của gian hàng", ["channel-ops"], ["revenue_vnd", "profit_vnd"]),
                      ("Chuyên viên tối ưu listing", "tiêu đề, ảnh, từ khoá", ["listing-seo"], ["listing_ctr"]),
                      ("Chuyên viên chương trình sàn", "flash sale, voucher, campaign", ["campaign-ops"], ["campaign_roi"]),
                      ("Chuyên viên đánh giá và phản hồi", "phản hồi đánh giá thật, không mua đánh giá", ["review-reply"], ["shop_rating"]),
                      ("Chuyên viên phân tích gian hàng", "số liệu gian hàng hằng ngày", ["bao-cao-ngay"], ["report_accuracy"])]},
    "D09": {"head": "Trưởng phòng Affiliate", "focus": ["TikTok Affiliate", "Shopee Affiliate", "Facebook Affiliate", "YouTube Affiliate", "website review", "email newsletter", "Lazada Affiliate", "AccessTrade", "Ecomobi"],
            "roles": [("Chuyên viên chọn chiến dịch", "hoa hồng, tỉ lệ chuyển đổi, uy tín", ["commission-analysis"], ["epc_vnd"]),
                      ("Người sáng tạo nội dung affiliate", "review trung thực có gắn nhãn", ["content-factory"], ["clicks", "conversions"]),
                      ("Chuyên viên đối soát hoa hồng", "hoa hồng chờ duyệt và đã trả", ["reconciliation"], ["recon_gap_vnd"]),
                      ("Chuyên viên SEO", "từ khoá mua hàng", ["seo"], ["organic_clicks"]),
                      ("Chuyên viên phân tích affiliate", "hiệu quả theo link", ["bao-cao-ngay"], ["report_accuracy"])]},
    "D10": {"head": "Trưởng phòng Content Marketing", "focus": ["Facebook", "TikTok", "Shopee", "YouTube", "Instagram", "Zalo OA", "website/blog", "email", "Threads"],
            "roles": [("Chiến lược gia nội dung", "lịch nội dung và trụ cột", ["content-strategy"], ["calendar_adherence"]),
                      ("Copywriter", "viết bài theo giọng thương hiệu", ["copywriting"], ["copy_qc_pass"]),
                      ("Biên tập viên", "soát giọng, giá, thông tin sản phẩm", ["editing"], ["error_rate"]),
                      ("Chuyên viên lên lịch đăng", "đăng đúng giờ trong quyền hạn", ["scheduling"], ["on_time_rate"]),
                      ("Chuyên viên phân tích nội dung", "bài nào ra đơn", ["content-analytics"], ["insight_adoption"])]},
    "D11": {"head": "Giám đốc Sáng tạo", "focus": ["ảnh sản phẩm", "ảnh người mẫu AI", "video ngắn", "video dài", "giọng đọc", "nhạc nền", "thiết kế thời trang"],
            "roles": [("Nhà sản xuất sáng tạo", "điều phối bản brief đến thành phẩm", ["creative-brief"], ["on_brief_rate"]),
                      ("Nghệ sĩ AI", "tạo tài sản bằng công cụ được cấp", ["image-gen", "video-gen"], ["assets_approved"]),
                      ("Chuyên viên kiểm soát chất lượng sáng tạo", "đúng sản phẩm, không sai lệch", ["creative-qc"], ["qc_escape_rate"]),
                      ("Chuyên viên bản quyền", "nguồn nhạc, hình, quyền sử dụng", ["copyright-review"], ["copyright_incidents"]),
                      ("Chuyên viên thiết kế thumbnail", "ảnh bìa tăng CTR", ["thumbnail"], ["thumb_ctr"])]},
    "D12": {"head": "Trưởng phòng Performance Marketing", "focus": ["Facebook Ads", "TikTok Ads", "Shopee Ads", "Google Ads", "YouTube Ads", "retargeting"],
            "roles": [("Chuyên viên lên chiến dịch", "dựng camp TẮT chờ duyệt", ["doi-ads"], ["roas"]),
                      ("Chuyên viên tối ưu ngân sách", "tắt/giữ/tăng theo dữ liệu", ["budget-optimizer"], ["cpa_vnd"]),
                      ("Chuyên viên thử nghiệm A/B", "thiết kế thử nghiệm có ý nghĩa thống kê", ["ab-testing"], ["tests_concluded"]),
                      ("Chuyên viên đo lường", "pixel, sự kiện, attribution", ["tracking"], ["tracking_coverage"]),
                      ("Chuyên viên kiểm soát quảng cáo", "chính sách quảng cáo, chống chi vượt", ["ads-guardian"], ["policy_rejections"])]},
    "D13": {"head": "Trưởng phòng Chăm sóc khách hàng", "focus": ["Messenger", "Zalo", "TikTok inbox", "Shopee chat", "điện thoại", "email"],
            "roles": [("Tư vấn viên", "tư vấn size, mẫu, chốt đơn", ["tu-van"], ["csat", "close_rate"]),
                      ("Chuyên viên hậu mãi", "đổi trả, bảo hành", ["after-sales"], ["resolution_time_h"]),
                      ("Chuyên viên xử lý khiếu nại", "khiếu nại và hoàn tiền theo chính sách", ["complaints"], ["escalation_rate"]),
                      ("Chuyên viên giữ chân khách", "khách cũ quay lại", ["reactivate"], ["repeat_rate"]),
                      ("Chuyên viên kiểm soát chất lượng hội thoại", "soát hội thoại đúng chính sách", ["chat-qc"], ["qa_score"])]},
    "D14": {"head": "Trưởng phòng Vận hành", "focus": ["xử lý đơn", "kho", "vận chuyển", "hoàn hàng", "COD"],
            "roles": [("Điều phối viên", "luồng đơn đúng hạn", ["order-ops"], ["on_time_ship_rate"]),
                      ("Chuyên viên tồn kho", "dự báo nhập hàng", ["inventory-planner"], ["stockout_days"]),
                      ("Chuyên viên đối soát vận chuyển", "phí ship, COD", ["shipping-audit"], ["cod_gap_vnd"]),
                      ("Chuyên viên kiểm soát hoàn", "nguyên nhân hoàn và giảm hoàn", ["return-radar"], ["return_rate"])]},
    "D15": {"head": "Kế toán trưởng AI", "focus": ["doanh thu", "chi phí", "đối soát sàn", "thuế", "MINCOIN"],
            "roles": [("Kế toán viên", "ghi nhận có chứng từ", ["bookkeeping"], ["entries_with_source"]),
                      ("Chuyên viên đối soát", "khớp tiền về với đơn", ["reconciliation"], ["unmatched_vnd"]),
                      ("Chuyên viên phân tích tài chính", "P&L đơn vị kinh doanh", ["pnl"], ["forecast_error"]),
                      ("Chuyên viên ngân quỹ", "dòng tiền và ngân sách MINCOIN", ["treasury"], ["budget_variance"])]},
    "D16": {"head": "Trưởng phòng Công nghệ", "focus": ["tích hợp MinMin OS", "tích hợp MinMin Office", "kết nối sàn", "Command Center", "dữ liệu"],
            "roles": [("Kỹ sư backend", "API và dữ liệu", ["python", "typescript"], ["defects_escaped"]),
                      ("Kỹ sư tích hợp", "MCP, webhook, connector", ["mcp"], ["connector_uptime"]),
                      ("Kỹ sư kiểm thử", "kiểm thử độc lập", ["qa"], ["regressions_caught"]),
                      ("Kỹ sư DevOps", "triển khai, sao lưu, khôi phục", ["devops"], ["mttr_min"]),
                      ("Kỹ sư frontend", "giao diện tiếng Việt", ["frontend"], ["ux_defects"])]},
    "D17": {"head": "Trưởng phòng Dữ liệu", "focus": ["bán hàng", "marketing", "tài chính", "nhân sự AI", "hệ thống"],
            "roles": [("Kỹ sư dữ liệu", "đường ống dữ liệu có nguồn", ["etl"], ["data_freshness_h"]),
                      ("Nhà phân tích BI", "chỉ số và dashboard", ["bi"], ["metric_disputes"]),
                      ("Nhà khoa học dữ liệu", "dự báo và phát hiện bất thường", ["forecasting"], ["forecast_mape"])]},
    "D18": {"head": "Trưởng phòng Pháp lý", "focus": ["chính sách nền tảng", "quảng cáo", "bản quyền", "thuế và hoá đơn", "dữ liệu cá nhân"],
            "roles": [("Chuyên viên tuân thủ", "soát trước khi phát hành", ["compliance-check"], ["violations_prevented"]),
                      ("Chuyên viên pháp chế", "hợp đồng và điều khoản", ["contract-review"], ["legal_incidents"])]},
    "D19": {"head": "Giám đốc An ninh", "focus": ["quyền truy cập", "bí mật và khoá", "prompt injection", "sự cố", "sao lưu"],
            "roles": [("Chuyên viên an ninh", "giám sát và phòng ngừa", ["security-audit"], ["incidents_detected"]),
                      ("Chuyên viên ứng cứu sự cố", "cô lập và khôi phục", ["incident-response"], ["mttr_min"])]},
    "D20": {"head": "Trưởng ban Kiểm toán", "focus": ["tài chính", "lương MINCOIN", "chất lượng phần mềm", "KPI", "quy trình"],
            "roles": [("Kiểm toán viên", "kiểm toán độc lập có bằng chứng", ["audit"], ["findings_confirmed"]),
                      ("Chuyên viên quản lý chất lượng", "kiểm tra chéo kết quả", ["qa-review"], ["false_accepts"])]},
}

# Base salary MNC / period by level (1 exec, 2 head, 3 lead, 4 specialist)
BASE_SALARY = {1: 5000, 2: 3000, 3: 2000, 4: 1200}

VN_GIVEN = ["An", "Bình", "Châu", "Dung", "Giang", "Hà", "Hải", "Hạnh", "Hiếu", "Hoa", "Huy", "Khánh", "Lan", "Linh",
            "Long", "Mai", "Minh", "My", "Nam", "Ngân", "Ngọc", "Nhi", "Phong", "Phúc", "Quân", "Quỳnh", "Sơn", "Tâm",
            "Thảo", "Thư", "Trang", "Trí", "Trung", "Tú", "Tuấn", "Uyên", "Vân", "Việt", "Vy", "Yến"]
VN_FAMILY = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý"]


def seats():
    """Yield seat dicts in a stable order. Exactly the target headcount per department."""
    out = []
    i = 0
    for code, did, dname, mission, n, kpi_kind, _ind in DEPARTMENTS:
        if did == "D01":
            for eid, title, resp in EXECUTIVES:
                out.append(dict(id=eid, department=did, level=1, title=title, specialty=resp, focus="toàn công ty",
                                skills=["strategy", "reporting"], kpis=["company_net_profit_vnd", "goal_completion"],
                                manager=None if eid == "EXE-CEO" else "EXE-CEO"))
            continue
        spec = ROLES[did]
        dept_seats = [dict(id=f"{did}-001", department=did, level=2, title=spec["head"], specialty=mission,
                           focus="toàn phòng", skills=["management", "planning"], kpis=["dept_kpi", "dept_cost_mnc"],
                           manager=None)]
        combos = [(r, f) for f in spec["focus"] for r in spec["roles"]]
        k = 0
        leads: dict[str, str] = {}
        while len(dept_seats) < n:
            if k >= len(combos):
                raise ValueError(f"{did}: not enough distinct role x focus combos for {n} seats")
            (title, specialty, skills, kpis), focus = combos[k]
            k += 1
            sid = f"{did}-{len(dept_seats) + 1:03d}"
            is_lead = focus not in leads
            if is_lead:
                leads[focus] = sid
            dept_seats.append(dict(id=sid, department=did, level=3 if is_lead else 4,
                                   title=(f"Trưởng nhóm {focus}" if is_lead else title), specialty=f"{specialty} - {focus}",
                                   focus=focus, skills=list(skills), kpis=list(kpis),
                                   manager=f"{did}-001" if is_lead else leads[focus]))
        out.extend(dept_seats)
        i += 1
    # department heads report to the right executive
    head_exec = {"D02": "EXE-CSO", "D03": "EXE-CHRO", "D04": "EXE-CSO", "D05": "EXE-CSO", "D06": "EXE-COO",
                 "D07": "EXE-COO", "D08": "EXE-COO", "D09": "EXE-CMO", "D10": "EXE-CMO", "D11": "EXE-CMO",
                 "D12": "EXE-CMO", "D13": "EXE-COO", "D14": "EXE-COO", "D15": "EXE-CFO", "D16": "EXE-CTO",
                 "D17": "EXE-CTO", "D18": "OWNER", "D19": "OWNER", "D20": "OWNER"}
    for s in out:
        if s["level"] == 2:
            mgr = head_exec[s["department"]]
            s["manager"] = None if mgr == "OWNER" else mgr
            s["reports_to_owner"] = mgr == "OWNER"
    for idx, s in enumerate(out):
        s["name"] = f"{VN_FAMILY[idx % len(VN_FAMILY)]} {VN_GIVEN[(idx * 7) % len(VN_GIVEN)]}"
    return out


TOTAL_SEATS = sum(d[4] for d in DEPARTMENTS)
