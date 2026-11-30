# Deliverable: Xác thực nhu cầu và schema theo Persona, đối chuẩn nền tảng và tham vấn GVHD (`TASK-QA-03`)

| Thuộc tính | Giá trị |
| :--- | :--- |
| **Task ID** | `TASK-QA-03` |
| **Chu kỳ / Phạm vi** | Cycle 08 / TLCN (Phase 1) — Tầng Discovery (`docs/contracts/`, `src/acdp/v2/`) |
| **Nhóm thực hiện** | Đỗ Kiến Hưng (`@darktheDE`) & Nguyễn Văn Quang Duy (`@QuangDuyReal`) |
| **Giảng viên hướng dẫn** | ThS. Trần Quang Khải (Khoa CNTT, Trường ĐH Công nghệ Kỹ thuật TP.HCM — HCM-UTE) |
| **Ngày hoàn thành** | `2026-11-29` |
| **Trạng thái** | `Complete` (Đã kiểm chứng tự động schema Silver/Gold/OLTP, đo tỷ lệ điền trên Cloudflare R2 và đạt 7 trụ cột `DIR-024`) |

---

## 1. Tóm tắt điều hành và ma trận kiểm chứng 3 trục

Ở giai đoạn Tiểu luận chuyên ngành, nền tảng ACDP đang hoàn thiện lõi dữ liệu và giao diện trình diễn nên chưa thể tổ chức khảo sát diện rộng trên cộng đồng sinh viên thật (hạng mục này được chuyển sang `TASK-USR-01` ở giai đoạn Khóa luận tốt nghiệp theo `DIR-023`). Để bảo đảm thiết kế schema Silver/Gold/OLTP và tập câu hỏi nghiệp vụ bám sát nhu cầu thực tế ngay trong kỳ TLCN, nhóm triển khai quy trình xác thực 3 chiều được mã hóa thành hợp đồng máy đọc được tại [`docs/contracts/qa03-personas-and-business-questions.yaml`](../contracts/qa03-personas-and-business-questions.yaml) và kiểm chứng bằng [`src/acdp/v2/qa03_validation.py`](../../src/acdp/v2/qa03_validation.py).

Kết quả kiểm chứng tự động cho thấy ACDP đạt độ phủ **95.7%** tập trường lõi của Devpost (`22/23`), **95.7%** của Unstop (`22/23`), **93.8%** của YBox.vn (`15/16`), bổ sung **4 năng lực khác biệt hóa** (`Lineage`, `One-Pager GVHD`, `Học kỳ HK1/HK2/Hè HCM-UTE`, `RAG Citations`), ghi nhận **`0` cột bịa đặt** khi đối chiếu với Silver (`46+10+9` cột), Gold (`15` thực thể) và OLTP (`6` bảng), đồng thời chốt **24 câu hỏi nghiệp vụ ưu tiên (`BQ-01`..`BQ-24`)** mở khóa cho `TASK-QA-02`, `TASK-DQ-05` và `TASK-QA-07`.

| Trục kiểm chứng | Chuẩn mực và nguồn tham chiếu | Hiện thực hóa trong ACDP (`TASK-QA-03`) |
| :--- | :--- | :--- |
| **Lý thuyết (Requirements & Persona Validation)** | **Cooper (1999)** (*Goal-Directed Design*), **Pruitt & Grudin (2003, ACM DUX)** (*Personas: Practice and Theory*), **ISO/IEC/IEEE 29148:2018** (*Stakeholder Requirements Validation* — Clause 5 & 6). | Chuẩn hóa `3` bộ Persona (`P1`, `P2`, `P3`) gắn mục tiêu định lượng, nút thắt thực tế tại HCM-UTE, chuỗi thao tác `4–5` bước và tiêu chí chấp nhận kiểm chứng được. |
| **Thực tiễn (Product Discovery & Competitor Benchmarking)** | Đối chuẩn trực tiếp các trường lọc và hiển thị thực tế của **Devpost** (`Location`, `Status`, `Length`, `Interest tags`, `Host`, `Open to`, `Managed by`), **Unstop** (`Status`, `Type`, `Eligibility`, `Category`, `Payment`, `Team Size`, `Rounds`), và **YBox.vn** (`Thể loại`, `Địa điểm`, `Đối tượng`, `Hạn nộp`, `Giải thưởng`). | Lập ma trận đối chiếu `26` trường thuộc `8` nhóm chức năng tới đúng tên cột thật trên Silver v2, Gold Star Schema và OLTP PostgreSQL; đo độ phủ thực tế trên `24` cuộc thi Cloudflare R2. |
| **Người dùng & Chuyên gia miền (GVHD HCM-UTE)** | Tổng hợp `4` chủ điểm góp ý của **ThS. Trần Quang Khải** đã lưu vết tại `TASK-CLD-03`, `DIR-022`, `NT-013`, `TASK-SLV-02` và `DIR-023`. | Thiết lập biên bản tham vấn GVHD kèm danh sách kiểm duyệt `6` mục (`SO-01`..`SO-06`) và bàn giao `24` câu hỏi nghiệp vụ phân tầng `P0`/`P1`. |

---

## 2. Hồ sơ 3 Persona chuẩn hóa tại HCM-UTE

```mermaid
flowchart LR
    subgraph P1 ["P1: Sinh viên tìm thi"]
        P1A["/competitions<br/>Lọc ngành, miễn phí, hạn nộp"] --> P1B["/competitions/[key]<br/>Xem giải 1:N & lịch vòng"]
        P1B --> P1C["/copilot<br/>Hỏi thể lệ có trích dẫn URL"]
        P1C --> P1D["/bookmarks<br/>Lưu theo competition_key"]
    end

    subgraph P2 ["P2: Trưởng nhóm ghép đội"]
        P2A["/profile<br/>Mini-CV & CV PDF"] --> P2B["/competitions/[key]<br/>Kiểm tra team_size & kỹ năng"]
        P2B --> P2C["TASK-SRV-02 (OLTP)<br/>Tạo & duyệt thành viên đội"]
        P2C --> P2D["/teams/[teamId]<br/>Xuất One-Pager gửi GVHD"]
    end

    subgraph P3 ["P3: Giảng viên duyệt đội"]
        P3A["Nhận link One-Pager<br/>Thẩm định đội trong 30 giây"] --> P3B["Kiểm tra official_rules_url<br/>& hạn nộp theo đội"]
        P3B --> P3C["/dashboard<br/>Xem mùa vụ HK1/HK2/Hè & BTC"]
        P3C --> P3D["MotherDuck / Admin<br/>Kiểm tra thẻ điểm DataOps"]
    end

    P2D -->|"Gửi email / link ngoài hệ thống"| P3A
```

| Thuộc tính | `P1`: Sinh viên tìm thi | `P2`: Trưởng nhóm ghép đội | `P3`: Giảng viên duyệt đội / Khoa |
| :--- | :--- | :--- | :--- |
| **Đại diện** | Minh (SV năm 2–3 ngành KTDL / CNTT, HCM-UTE) | Lan (SV năm 3–4 lập đội Hackathon / Datathon / NCKH) | ThS. Trần Quang Khải (GVHD & phụ trách chuyên môn FIT-HCM-UTE) |
| **Mục tiêu cốt lõi** | Tìm nhanh cuộc thi CNTT/AI miễn phí đang mở, tránh trôi hạn chót và tra cứu thể lệ có trích dẫn URL gốc. | Kiểm tra sĩ số đội, điều kiện bậc học/kỹ năng, tìm đồng đội qua Mini-CV và tổng hợp thông tin gửi GVHD. | Thẩm định tính hợp lệ cuộc thi và hồ sơ nhóm trong 30 giây, bám sát lịch học kỳ HK1/HK2/Hè và hệ sinh thái BTC. |
| **Nút thắt thực tế** | Tin cuộc thi trôi trên Facebook, thể lệ PDF 10–30 trang, lẫn bài hết hạn và link quảng cáo trung gian. | Đăng bài tìm bạn rời rạc, thiếu thông tin `requires_advisor` và `team_registration_deadline`, gom CV thủ công. | Không có thời gian đăng nhập cổng quản trị phức tạp; yêu cầu bảo vệ quyền riêng tư liên hệ cá nhân giảng viên (`NT-013`). |
| **Bộ lọc & trường cốt lõi** | `domain_slugs`, `registration_status`, `is_free`, `mode_canonical`, `total_prize_vnd`, `registration_deadline_date`. | `team_size_min/max`, `team_profile`, `eligibility_level`, `allowed_majors`, `required_skills`, `official_rules_url`, `skills_json`. | `academic_year`, `academic_term`, `organizer_tier`, `role_type`, `official_rules_url`, `organizer_contact`, `requires_advisor`. |
| **Điểm chạm giao diện** | `/competitions`, `/competitions/[key]`, `/copilot`, `/bookmarks`, `/dashboard`. | `/profile`, `/competitions/[key]`, `/teams/[teamId]` (`TASK-SRV-02/03`). | `/teams/[teamId]` (One-Pager), `/dashboard`, `/competitions/[key]`, `/admin`. |
| **Kịch bản xác thực** | Lọc giải AI miễn phí Online/Hybrid; hỏi Copilot điều kiện chấm điểm; lưu bookmark không lệch khóa. | Tạo Mini-CV >= 80%; kiểm tra đội <= 4 người; xuất One-Pager 1 trang gửi giảng viên. | Xác minh thể lệ gốc trong 30 giây; xem biểu đồ HK1/HK2/Hè tránh trùng lịch thi cuối kỳ. |

---

## 3. Ma trận đối chuẩn trường dữ liệu (Devpost vs Unstop vs YBox.vn vs ACDP)

Ma trận dưới đây đối chiếu **26 trường dữ liệu và bộ lọc** thuộc **8 nhóm chức năng** từ 3 nền tảng thực tế vào đúng các cột đã được kiểm chứng tự động trong Silver v2 (`46 + 10 + 9` cột), Gold Star Schema (`15` bảng/mart) và PostgreSQL OLTP (`6` bảng).

| Mã | Nhóm & Trường dữ liệu | Devpost | Unstop | YBox.vn | Trạng thái ACDP | Ánh xạ Schema ACDP (`layer.table.column`) |
| :---: | :--- | :--- | :--- | :--- | :---: | :--- |
| `CF-01` | Tên cuộc thi & khẩu hiệu | `Supported` | `Supported` | `Supported` | `covered_live` | `silver.competitions.name`, `tagline`; `gold.dim_competition.name`; `gold.mart_competition_explorer.name` |
| `CF-02` | Trang chính thức & khóa thực thể | `Supported` | `Supported` | `Partial` | `covered_live` | `silver.competitions.url`, `competition_key`, `natural_key`, `merged_source_urls`; `gold.dim_competition.canonical_url` |
| `CF-03` | Tóm tắt nội dung & đề bài | `Supported` | `Supported` | `Supported` | `covered_live` | `silver.competitions.summary`, `challenge_overview`; `gold.mart_competition_explorer.challenge_overview` |
| `CF-04` | Đơn vị tổ chức & tài trợ tách vai | `Supported` | `Supported` | `Partial` | `covered_live` | `silver.competitions.organizers`, `partners_and_sponsors`; `gold.dim_organizer.*`, `gold.bridge_competition_organizer.role_type` |
| `CF-05` | Truy vết nguồn gốc (Lineage) | `Absent` | `Absent` | `Absent` | `acdp_differentiator` | `silver.competitions.source_url`, `bronze_key`, `extracted_at`, `extractor_model`, `schema_version`; `gold.dim_competition.source_batch_file` |
| `CF-06` | Nhóm lĩnh vực chuẩn hóa | `Supported` | `Supported` | `Supported` | `covered_live` | `silver.competitions.category`; `gold.dim_domain.*`, `gold.bridge_competition_domain.allocation_weight`, `gold.mart_domain_analytics.*` |
| `CF-07` | Kỹ năng & công nghệ yêu cầu | `Partial` | `Partial` | `Absent` | `covered_silver_v2` | `silver.competitions.required_skills`; `oltp.user_profiles.skills_json` |
| `CF-08` | Trạng thái mở/sắp mở/đóng | `Supported` | `Supported` | `Partial` | `covered_live` | `silver.competitions.registration_status`; `gold.dim_competition.registration_status`, `gold.mart_competition_explorer.registration_status` |
| `CF-09` | Mốc hạn ĐK & ngày diễn ra (ISO) | `Supported` | `Supported` | `Supported` | `covered_live` | `silver.competitions.registration_start_date`, `registration_deadline_date`, `event_start_date`, `event_end_date`; `gold.fact_competitions.*_date_sk` |
| `CF-10` | Thời lượng & mùa giải năm | `Supported` | `Partial` | `Absent` | `covered_live` | `silver.competitions.season_year`; `gold.fact_competitions.duration_days` |
| `CF-11` | Chi tiết các vòng thi 1:N | `Supported` | `Supported` | `Partial` | `covered_live` | `silver.timeline_stages.stage_order`, `stage_name`, `start_date_iso`, `end_date_iso`; `gold.fact_timeline_stages.*`, `stage_count` |
| `CF-12` | Hạn ĐK riêng theo đội | `Partial` | `Supported` | `Absent` | `covered_silver_v2` | `silver.competitions.team_registration_deadline`, `team_registration_deadline_date` |
| `CF-13` | Quy mô đội min/max & hồ sơ đội | `Supported` | `Supported` | `Partial` | `covered_live` | `silver.competitions.team_size_min`, `team_size_max`, `team_description`; `gold.dim_competition.team_profile`, `gold.mart_team_and_mode_matrix.team_profile` |
| `CF-14` | Thi cá nhân vs bắt buộc đội | `Supported` | `Supported` | `Absent` | `covered_silver_v2` | `silver.competitions.is_team_required`, `is_individual_allowed` |
| `CF-15` | Hồ sơ Mini-CV ghép đội | `Supported` | `Supported` | `Absent` | `covered_live` | `oltp.user_profiles.faculty`, `major`, `academic_year`, `skills_json`, `preferred_roles_json`, `cv_url`, `is_open_to_team` |
| `CF-16` | Đối tượng dự thi tổng quát | `Supported` | `Supported` | `Supported` | `covered_live` | `silver.competitions.target_audience`; `gold.dim_competition.target_audience`, `gold.mart_competition_explorer.target_audience` |
| `CF-17` | Cấp bậc & ngành học cho phép | `Partial` | `Supported` | `Partial` | `covered_silver_v2` | `silver.competitions.eligibility_level`, `allowed_majors` |
| `CF-18` | Tổng quỹ giải chuẩn hóa VNĐ | `Supported` | `Supported` | `Partial` | `covered_live` | `silver.competitions.total_prize_pool`, `total_prize_vnd`; `gold.fact_competitions.total_prize_vnd`, `gold.mart_kpi_overview.total_prize_pool_vnd` |
| `CF-19` | Cơ cấu giải 1:N & học bổng | `Supported` | `Supported` | `Partial` | `covered_live` | `silver.prizes.tier_rank`, `tier`, `reward`, `quantity`, `currency`, `prize_type`, `estimated_value_vnd`, `is_scholarship`; `gold.fact_prize_tiers.*` |
| `CF-20` | Lệ phí & bộ lọc Miễn phí | `Supported` | `Supported` | `Partial` | `covered_live` | `silver.competitions.participation_fee`; `gold.dim_competition.is_free`, `gold.mart_competition_explorer.is_free` |
| `CF-21` | Hình thức (Online/Offline/Hybrid) | `Supported` | `Supported` | `Supported` | `covered_live` | `silver.competitions.mode`, `location`; `gold.dim_competition.mode_canonical`, `gold.mart_team_and_mode_matrix.mode_canonical` |
| `CF-22` | Nền tảng nộp bài | `Supported` | `Supported` | `Absent` | `covered_live` | `silver.competitions.submission_platform`; `gold.dim_competition.submission_platform` |
| `CF-23` | Thể lệ gốc, liên hệ BTC & GVHD | `Partial` | `Partial` | `Absent` | `acdp_differentiator` | `silver.competitions.official_rules_url`, `organizer_contact`, `requires_advisor` |
| `CF-24` | Mùa vụ học kỳ HK1/HK2/Hè | `Absent` | `Absent` | `Absent` | `acdp_differentiator` | `gold.dim_date.academic_year`, `academic_term`; `gold.mart_seasonality_academic.academic_term` |
| `CF-25` | RAG Q&A trích dẫn URL chính thức | `Absent` | `Absent` | `Absent` | `acdp_differentiator` | `oltp.chat_sessions.title`, `oltp.chat_messages.content`, `citations_json` |
| `CF-26` | Tín hiệu phổ biến cộng đồng | `Supported` | `Supported` | `Partial` | `deferred_kltn` | Hoãn sang `TASK-USR-01` (KLTN) khi triển khai tới CLB sinh viên thực tế |

---

## 4. Benchmark độ phủ đối chuẩn và kiểm toán dữ liệu Live R2

Toàn bộ chỉ số bên dưới được đo trực tiếp ngày `2026-11-29` bằng lệnh `uv run python -m acdp.v2.qa03_validation --verify --audit-r2` và lưu vết tại [`docs/experiments/data/qa03-validation-summary.json`](../experiments/data/qa03-validation-summary.json).

### 4.1. Độ phủ cấu trúc trường dữ liệu so với 3 nền tảng đối thủ

| Nền tảng đối chuẩn | Số trường có hỗ trợ (Supported/Partial) | Số trường ACDP bao phủ | Tỷ lệ bao phủ (%) | Ghi chú phân tích |
| :--- | :---: | :---: | :---: | :--- |
| **Devpost** (Global Hackathons) | `23` | `22` | **`95.7%`** | Chỉ hoãn `CF-26` (lượt thí sinh tham gia công khai) sang KLTN; ACDP bổ sung thêm `3` nhóm khác biệt hóa (`CF-05`, `CF-24`, `CF-25`). |
| **Unstop** (Student Competitions) | `23` | `22` | **`95.7%`** | Đã bao phủ đầy đủ lọc `Eligibility`, `Payment`, `Team Size`, `Rounds`; phát hiện `CF-07`, `CF-12`, `CF-14`, `CF-17` mới dừng ở Silver v2 chờ nối lên Gold/API ở `TASK-QA-02`. |
| **YBox.vn** (Vietnam Youth Portal) | `16` | `15` | **`93.8%`** | Đạt độ phủ cao và bổ sung chuẩn hóa URL chính thức (`DIR-022`), quy đổi VNĐ có đơn vị (`CF-18`), phân loại lĩnh vực chống lặp và tra cứu RAG trích dẫn URL. |

### 4.2. Tỷ lệ điền thực tế của các trường đối chuẩn trên Live Cloudflare R2 (Chỉ đọc, $N = 24$)

| Trường đối chuẩn trọng tâm (`Silver` / `Gold` trên R2) | Số bản ghi có dữ liệu / Tổng | Tỷ lệ điền (%) | Nhận xét bàn giao cho `TASK-QA-02` & `TASK-DQ-02` |
| :--- | :---: | :---: | :--- |
| `silver.url` & `gold.domain_classified` | `24 / 24` | **`100.0%`** | Khớp chuẩn xuất bản trang chính thức và phân loại `5` nhóm ngành. |
| `gold.stage_count_gt_0` & `gold.mode_canonical_known` | `23 / 24` | **`95.8%`** | Độ phủ lịch trình vòng thi và hình thức thi đạt ngưỡng cao. |
| `gold.prize_tier_count_gt_0` | `22 / 24` | **`91.7%`** | Còn `2` cuộc thi thông báo sơ bộ chưa có cơ cấu giải chi tiết (`EC-G2`). |
| `silver.registration_deadline_date` | `18 / 24` | **`75.0%`** | Còn `6` cuộc thi thiếu hạn chót (`date_sk = -1`), cần kiểm soát ở `TASK-DQ-05`. |
| `silver.team_size_max` & `gold.total_prize_vnd_gt_0` | `17 / 24` | **`70.8%`** | Nhóm trường phụ thuộc nội dung trang nguồn, giữ mức theo dõi mềm ở `W05`. |
| `silver.official_rules_url` | `2 / 24` | **`8.3%`** | Trường bổ sung tùy chọn theo `DIR-022` (ít xuất hiện file `.pdf`/`.docx` ở giải nhỏ). |
| `silver.required_skills` & `silver.organizer_contact` | `0 / 24` | **`0.0%`** | Ảnh chụp R2 `2026-11-23` được bóc tách trước khi hoàn thiện luật trích xuất mới; cần đánh giá trên golden dataset tại `TASK-DQ-02` và xác định đường tiêu thụ tại `TASK-QA-02`. |

---

## 5. Biên bản tổng hợp tham vấn GVHD (ThS. Trần Quang Khải)

Tổng hợp có cấu trúc `4` chủ điểm góp ý chuyên môn của Giảng viên hướng dẫn đã được ghi nhận xuyên suốt quá trình phát triển hệ thống và bảng kiểm duyệt để thống nhất trong buổi làm việc tiếp theo.

| Mã | Chủ điểm góp ý | Nguồn lưu vết trong Repo | Tác động trực tiếp lên Schema & Kiến trúc | Trạng thái |
| :---: | :--- | :--- | :--- | :---: |
| **`ADV-01`** | **Đồng bộ Full Cloud Free-Tier**: Dữ liệu cuộc thi không đòi hỏi cô lập bảo mật nội bộ như doanh nghiệp, nên chuyển đồng bộ sang Cloud thay vì Hybrid local/cloud. | [`TASK-CLD-03`](./TASK-CLD-03-full-cloud-free-tier-architecture.md), [`ADR-0002`](../adr/0002-full-cloud-free-tier-architecture.md) | Chốt lưu toàn bộ Medallion Parquet trên Cloudflare R2 (`DIR-021`), FastAPI + DuckDB `httpfs`, Supabase PostgreSQL, Qdrant Cloud và Next.js trên Vercel. | `Applied` |
| **`ADV-02`** | **Phạm vi CNTT/AI sinh viên & trang chính thức**: Chỉ lấy cuộc thi CNTT/AI/Data/Security/Lập trình cho sinh viên năm hiện tại ± 1 và quy chiếu tin tổng hợp về trang chủ BTC. | `DIR-022`, [`TASK-DQ-03`](./TASK-DQ-03-data-contracts-and-quality-gates.md), [`TASK-DQ-04`](./TASK-DQ-04-entity-resolution-and-dedup.md) | Chạy lọc scope + bộ quy tắc ODCS `C02/C03/C05/C08` tại Silver và khóa tự nhiên gắn mùa giải `#season=YYYY`. | `Applied` |
| **`ADV-03`** | **Quyền riêng tư Giảng viên & One-Pager 30 giây**: Không thu thập/phơi bày liên hệ cá nhân GVHD trái quy chế ở Phase 1; cung cấp bản tóm tắt 1 trang đủ thông tin để GVHD xem đội trong 30 giây. | [`NT-013`](./NT-013-business-technical-feasibility-review.md), [`TASK-SLV-02`](./TASK-SLV-02-silver-schema-and-parquet-validation.md), [`TASK-SRV-01`](./TASK-SRV-01-student-mini-cv-profile.md) | Bổ sung `official_rules_url`, `organizer_contact`, `requires_advisor`, `team_registration_deadline_date` vào Silver v2; thiết kế `/profile` ẩn SĐT với người ngoài và chuẩn bị `/teams/[teamId]` (`TASK-SRV-03`). | `Pending SRV-03` |
| **`ADV-04`** | **Phân tầng xác thực người dùng (TLCN vs KLTN)**: Dùng Persona + Đối chuẩn + Tham vấn GVHD cho TLCN; hoãn khảo sát sinh viên CLB thật (`SUS`) sang KLTN khi sản phẩm ready-for-prod. | `DIR-023`, [`TASK-QA-00`](./TASK-QA-00-task-gap-audit.md) | Khóa phạm vi `TASK-QA-03` ở TLCN và chuyển khảo sát thực tế $N \ge 30\text{--}50$ sang `TASK-USR-01` (Cycle 10). | `Applied` |

### Danh mục kiểm duyệt Schema dành cho buổi tham vấn GVHD tiếp theo

| Mã kiểm duyệt | Nội dung xin ý kiến xác nhận từ GVHD | Thành phần liên quan | Trạng thái |
| :---: | :--- | :--- | :---: |
| `SO-01` | Xác nhận bộ 3 Persona (`P1`, `P2`, `P3`) đại diện đủ nhu cầu cốt lõi tại FIT-HCM-UTE trong kỳ TLCN. | `qa03-personas-and-business-questions.yaml` | `Ready for review` |
| `SO-02` | Xác nhận giữ 5 nhóm ngành chuẩn hóa (`dim_domain`) và khung học kỳ HCM-UTE `HK1`/`HK2`/`Hè` (`dim_date`). | `gold.dim_domain`, `gold.dim_date` | `Ready for review` |
| `SO-03` | Xác nhận `4` trường `G4` (`official_rules_url`, `organizer_contact`, `requires_advisor`, `team_registration_deadline_date`) đáp ứng đủ góc nhìn GVHD duyệt đội trong 30 giây. | `silver.competitions` | `Ready for review` |
| `SO-04` | Xác nhận đưa `official_rules_url`, `organizer_contact`, `requires_advisor` và `required_skills` từ Silver lên Gold/API trước khi hoàn thiện `TASK-SRV-02/03`. | `gold.mart_competition_explorer` | `Pending QA-02 RTM` |
| `SO-05` | Xác nhận bộ `24` câu hỏi nghiệp vụ (`BQ-01`..`BQ-24`) làm chuẩn nghiệm thu cho `TASK-QA-02`, `TASK-DQ-05` và `TASK-QA-07`. | `qa03-personas-and-business-questions.yaml` | `Ready for review` |
| `SO-06` | Xác nhận dời trường tín hiệu phổ biến cộng đồng (`CF-26`) và khảo sát CLB (`SUS`) sang `TASK-USR-01` (KLTN). | `TASK-USR-01` | `Ready for review` |

---

## 6. Danh mục 24 câu hỏi nghiệp vụ ưu tiên (`BQ-01`..`BQ-24`)

Bộ câu hỏi được phân bổ theo đúng tỷ trọng nhu cầu thực tế (`10` câu cho `P1`, `7` câu cho `P2`, `7` câu cho `P3`; gồm `16` câu `P0` và `8` câu `P1`), làm đầu vào bắt buộc cho `TASK-QA-02` (`24/24` câu), `TASK-DQ-05` (`19/24` câu trên Gold), `TASK-QA-07` (`6/24` câu trên RAG) và `TASK-DQ-02` (`2/24` câu đánh giá Silver).

| Mã | Persona | Ưu tiên | Câu hỏi nghiệp vụ cần giải đáp | Tầng & Bảng phục vụ | Task tiêu thụ |
| :---: | :---: | :---: | :--- | :--- | :--- |
| `BQ-01` | `P1` | `P0` | Hiện có bao nhiêu cuộc thi CNTT/AI đang mở, tỷ lệ miễn phí và tổng quỹ giải thưởng toàn hệ thống? | `gold.mart_kpi_overview` | `QA-02`, `DQ-05` |
| `BQ-02` | `P1` | `P0` | Những cuộc thi nào thuộc lĩnh vực AI & Khoa học Dữ liệu đang mở hoặc sắp diễn ra? | `gold.mart_competition_explorer`, `bridge_competition_domain`, `dim_domain` | `QA-02`, `DQ-05`, `QA-07` |
| `BQ-03` | `P1` | `P0` | Các cuộc thi miễn phí tham gia và tổ chức theo hình thức Online hoặc Hybrid gồm những cuộc thi nào? | `gold.mart_competition_explorer`, `dim_competition` | `QA-02`, `DQ-05` |
| `BQ-04` | `P1` | `P0` | Những cuộc thi nào sắp đóng đăng ký gần nhất để sinh viên ưu tiên nộp hồ sơ? | `gold.mart_competition_explorer`, `fact_competitions`, `dim_date` | `QA-02`, `DQ-05` |
| `BQ-05` | `P1` | `P1` | Top cuộc thi có tổng giá trị giải thưởng cao nhất hoặc có hỗ trợ học bổng là những cuộc thi nào? | `gold.mart_competition_explorer`, `fact_competitions` | `QA-02`, `DQ-05` |
| `BQ-06` | `P1` | `P0` | Chi tiết cơ cấu từng hạng giải (Quán quân, Á quân, Học bổng) của một cuộc thi cụ thể gồm những gì? | `gold.fact_prize_tiers`, `dim_competition` | `QA-02`, `DQ-05` |
| `BQ-07` | `P1` | `P0` | Lịch trình các vòng thi (Sơ loại, Bán kết, Chung kết) của một cuộc thi diễn ra vào các mốc ngày nào? | `gold.fact_timeline_stages`, `dim_date`, `dim_competition` | `QA-02`, `DQ-05` |
| `BQ-08` | `P1` | `P0` | Điều kiện dự thi, quy chế chấm điểm và cách nộp bài chính thức của một cuộc thi cụ thể quy định thế nào? | `gold.mart_competition_explorer`, `oltp.chat_messages` (`RAG`) | `QA-02`, `QA-07` |
| `BQ-09` | `P1` | `P1` | Những cuộc thi An toàn Thông tin hoặc IoT & Hệ thống nhúng nào phù hợp cho sinh viên đại học? | `gold.mart_competition_explorer`, `dim_domain` (`RAG`) | `QA-02`, `DQ-05`, `QA-07` |
| `BQ-10` | `P1` | `P1` | Danh sách cuộc thi đã đánh dấu (bookmark) có còn mở đăng ký và tổng giải thưởng hiện tại bao nhiêu? | `oltp.saved_competitions`, `gold.mart_competition_explorer` | `QA-02`, `DQ-05` |
| `BQ-11` | `P2` | `P0` | Cuộc thi mục tiêu yêu cầu đội tối thiểu/tối đa bao nhiêu thành viên, có cho phép thi cá nhân không? | `gold.dim_competition`, `mart_competition_explorer`, `silver.competitions` | `QA-02`, `DQ-05`, `QA-07` |
| `BQ-12` | `P2` | `P0` | Cuộc thi nào phù hợp với nhóm nhỏ 2–4 sinh viên ngành Kỹ thuật Dữ liệu / CNTT? | `gold.mart_competition_explorer`, `silver.competitions` | `QA-02`, `DQ-05`, `QA-07` |
| `BQ-13` | `P2` | `P0` | Hồ sơ Mini-CV cần những trường nào để đồng đội kiểm tra kỹ năng và tải CV trước khi ghép đội? | `oltp.user_profiles`, `oltp.users` | `QA-02` |
| `BQ-14` | `P2` | `P1` | Cuộc thi đòi hỏi các kỹ năng chuyên môn gì để đối chiếu với hồ sơ năng lực thành viên trong nhóm? | `silver.competitions`, `oltp.user_profiles` (`RAG`) | `QA-02`, `QA-07` |
| `BQ-15` | `P2` | `P1` | Hạn chốt đăng ký danh sách đội thi có khác với hạn đăng ký chung không? | `silver.competitions` | `QA-02`, `DQ-02` |
| `BQ-16` | `P2` | `P0` | Khóa `competition_key` dùng khi tạo đội hoặc lưu bookmark có khớp 1-1 với Gold `dim_competition`? | `gold.dim_competition`, `oltp.saved_competitions` | `QA-02`, `DQ-05` |
| `BQ-17` | `P2` | `P0` | Bản tổng hợp gửi GVHD có hiển thị đủ link thể lệ gốc, liên hệ BTC và cờ yêu cầu GVHD không? | `silver.competitions`, `gold.mart_competition_explorer`, `oltp.user_profiles` | `QA-02`, `DQ-02` |
| `BQ-18` | `P3` | `P0` | Tổng quỹ giải thưởng và số cuộc thi phân bổ theo 5 nhóm lĩnh vực có bị cộng trùng ở giải đa ngành không? | `gold.mart_domain_analytics`, `bridge_competition_domain`, `mart_kpi_overview` | `QA-02`, `DQ-05` |
| `BQ-19` | `P3` | `P0` | Các cuộc thi học thuật tập trung vào tháng nào và học kỳ nào (`HK1`, `HK2`, `Hè`) tại HCM-UTE? | `gold.mart_seasonality_academic`, `dim_date`, `fact_competitions` | `QA-02`, `DQ-05` |
| `BQ-20` | `P3` | `P0` | Doanh nghiệp, trường đại học hay tổ chức cộng đồng nào đang tổ chức và tài trợ nhiều cuộc thi nhất? | `gold.mart_organizer_ecosystem`, `dim_organizer`, `bridge_competition_organizer` | `QA-02`, `DQ-05` |
| `BQ-21` | `P3` | `P1` | Phân bố cuộc thi theo hình thức tổ chức (`Online`/`Offline`/`Hybrid`) kết hợp quy mô đội hiện nay ra sao? | `gold.mart_team_and_mode_matrix`, `dim_competition` | `QA-02`, `DQ-05` |
| `BQ-22` | `P3` | `P1` | Thời lượng trung bình và số vòng thi của các cuộc thi hiện tại là bao nhiêu? | `gold.fact_competitions`, `fact_timeline_stages` | `QA-02`, `DQ-05` |
| `BQ-23` | `P3` | `P0` | Có bao nhiêu cuộc thi bị thiếu hạn chót (`date_sk = -1`), thiếu quy mô đội hoặc thiếu bảng giải chi tiết? | `gold.fact_competitions`, `dim_competition`, `dim_date` | `QA-02`, `DQ-05` |
| `BQ-24` | `P3` | `P1` | Bốn bảng tổng hợp tương thích BI (`gold_*`) có nhất quán với 6 mart mới không? | `gold.mart_domain_analytics`, `mart_team_and_mode_matrix`, `mart_seasonality_academic`, `mart_competition_explorer` | `QA-02`, `DQ-05` |

---

## 7. Hướng dẫn kiểm thử thủ công, triển khai CLI và kịch bản Demo GVHD

### Kịch bản Demo cho Giảng viên Hướng dẫn

- **Demo nhanh 5 phút**: Mở [`TASK-QA-03-persona-competitor-advisor-validation-visual-dossier.html`](./TASK-QA-03-persona-competitor-advisor-validation-visual-dossier.html) để trình bày 4 KPI độ phủ, sơ đồ chuỗi thao tác 3 Persona và biểu đồ đối chuẩn Devpost/Unstop/YBox; chạy Bước 1 (`pytest` + `ruff`) để xác minh bộ kiểm thử ngăn chặn cột bịa đặt hoạt động tự động.
- **Demo chuyên sâu 15 phút**: Chạy Bước 2 (`--verify --audit-r2`) để đọc trực tiếp tỷ lệ điền của 24 cuộc thi live trên Cloudflare R2 (`75.0%` deadline, `70.8%` team size, `0%` required_skills), đối chiếu danh sách 6 mục ký duyệt GVHD (`SO-01`..`SO-06`) và chỉ rõ cách 24 câu hỏi (`BQ-01`..`BQ-24`) truyền tiếp sang `TASK-QA-02`, `TASK-DQ-05` và `TASK-QA-07`.

### Bước 1: Chạy bộ kiểm thử tự động và kiểm tra tĩnh (`pytest` + `ruff`)

```powershell
uv run pytest tests/test_qa03_persona_validation.py -v ; if ($LASTEXITCODE -eq 0) { uv run ruff check src/acdp/v2/qa03_validation.py tests/test_qa03_persona_validation.py }
```

Captured Output:

```text
============================= test session starts =============================
platform win32 -- Python 3.11.14, pytest-9.2.0, pluggy-1.7.0 -- D:\Code\final-thesis\acdp-platform\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\Code\final-thesis\acdp-platform
configfile: pyproject.toml
plugins: anyio-4.16.0, langsmith-0.14.17
collecting ... collected 6 items

tests/test_qa03_persona_validation.py::test_qa03_contract_passes_full_schema_and_persona_validation PASSED [ 16%]
tests/test_qa03_persona_validation.py::test_competitor_coverage_thresholds PASSED [ 33%]
tests/test_qa03_persona_validation.py::test_negative_hallucinated_column_fails_validation PASSED [ 50%]
tests/test_qa03_persona_validation.py::test_negative_insufficient_business_questions_fails PASSED [ 66%]
tests/test_qa03_persona_validation.py::test_negative_missing_persona_or_invalid_persona_ref_fails PASSED [ 83%]
tests/test_qa03_persona_validation.py::test_cli_verify_writes_json_report PASSED [100%]

============================== 6 passed in 3.23s ==============================
All checks passed!
```

### Bước 2: Kiểm chứng hợp đồng QA-03 kết hợp đo độ phủ Live Cloudflare R2

```powershell
uv run python -m acdp.v2.qa03_validation --verify --audit-r2 --out docs/experiments/data/qa03-validation-summary.json
```

Captured Output:

```text
========================================================================================
TASK-QA-03 VALIDATION REPORT (D:\Code\final-thesis\acdp-platform\docs\contracts\qa03-personas-and-business-questions.yaml)
Status: PASSED | Elapsed: 2532.36 ms
----------------------------------------------------------------------------------------
Personas Standardized      : 3/3 (P1, P2, P3)
Competitor Benchmark Fields: 26 across 8/8 categories
  - ACDP Status Breakdown  : {'covered_live': 17, 'acdp_differentiator': 4, 'covered_silver_v2': 4, 'deferred_kltn': 1}
  - Devpost Field Coverage : 22/23 (95.7%)
  - Unstop Field Coverage  : 22/23 (95.7%)
  - YBox Field Coverage    : 15/16 (93.8%)
  - Schema Target Errors   : 0 hallucinated columns
Business Questions         : 24 (>= 20 required)
  - By Persona             : {'P1': 10, 'P2': 7, 'P3': 7}
  - By Priority            : {'P0': 16, 'P1': 8}
  - By Target Layer        : {'gold': 21, 'oltp': 5, 'rag': 3, 'silver': 6}
  - Downstream Handoff     : {'TASK-DQ-02': 2, 'TASK-DQ-05': 19, 'TASK-QA-02': 24, 'TASK-QA-07': 6}
----------------------------------------------------------------------------------------
Live R2 Read-Only Fill Audit (n=24 Silver / 24 Gold):
  - silver.url                        : 24/24 (100.0%)
  - silver.registration_deadline_date : 18/24 (75.0%)
  - silver.team_size_max              : 17/24 (70.8%)
  - silver.required_skills            : 0/24 (0.0%)
  - silver.official_rules_url         : 2/24 (8.3%)
  - silver.organizer_contact          : 0/24 (0.0%)
  - gold.total_prize_vnd_gt_0         : 17/24 (70.8%)
  - gold.prize_tier_count_gt_0        : 22/24 (91.7%)
  - gold.stage_count_gt_0             : 23/24 (95.8%)
  - gold.mode_canonical_known         : 23/24 (95.8%)
  - gold.domain_classified            : 24/24 (100.0%)
========================================================================================
>> [QA-03 REPORT SAVED] -> docs\experiments\data\qa03-validation-summary.json
```

---

## 8. Tài liệu và mã nguồn liên quan

Các thành phần tạo nên gói bàn giao `TASK-QA-03` bao gồm hợp đồng YAML [`qa03-personas-and-business-questions.yaml`](../contracts/qa03-personas-and-business-questions.yaml), bộ kiểm chứng [`src/acdp/v2/qa03_validation.py`](../../src/acdp/v2/qa03_validation.py), bộ kiểm thử [`tests/test_qa03_persona_validation.py`](../../tests/test_qa03_persona_validation.py), dữ liệu thực nghiệm [`qa03-validation-summary.json`](../experiments/data/qa03-validation-summary.json), báo cáo trực quan [`TASK-QA-03-persona-competitor-advisor-validation-visual-dossier.html`](./TASK-QA-03-persona-competitor-advisor-validation-visual-dossier.html), thư viện trích dẫn [`references.bib`](../academic/references.bib) và sổ cái [`task-registry.md`](../tasks/task-registry.md).

---

## 9. Search Provenance & Verifiable References (`DIR-020`)

Mọi truy vấn `search_web` và URL tham chiếu bên dưới đã được thực thi và xác minh trong phiên làm việc ngày `2026-11-29`:

| # | Search Query thực thi (`search_web`) | Mục đích kiểm chứng | Nguồn chính thức đã xác minh |
| :-: | :--- | :--- | :--- |
| 1 | `"Personas: Practice and Theory" Pruitt Grudin 2003 ACM doi 10.1145` | Nền tảng lý thuyết Persona gắn mục tiêu và kiểm chứng dữ liệu (DUX '03) | https://doi.org/10.1145/997078.997089 |
| 2 | `"ISO/IEC/IEEE 29148:2018" site:iso.org OR site:ieeexplore.ieee.org` | Chuẩn quốc tế về đặc tả và xác thực yêu cầu bên liên quan | https://www.iso.org/standard/72089.html |
| 3 | `"The Inmates Are Running the Asylum" Alan Cooper 1999 ISBN OR publisher` | Tài liệu gốc về phương pháp thiết kế hướng mục tiêu và Persona | https://www.cooper.com |
| 4 | `"devpost.com/hackathons" sidebar filters "Location" "Status" "Length" "Interest tags" "Host" "Open to" "Managed by"` | Xác minh bộ lọc và trường dữ liệu thực tế trên Devpost | https://devpost.com/hackathons |
| 5 | `"unstop.com/competitions" filters "Status" "Type" "Eligibility" "Category" "Payment" "Team Size" "Timing"` | Xác minh bộ lọc và trường dữ liệu thực tế trên Unstop | https://unstop.com/competitions |
| 6 | `Devpost hackathons filters fields eligibility team size prizes timeline Unstop competitions filters YBox.vn cuoc thi fields 2025 2026` | Đối chiếu trường thể loại, địa điểm và đối tượng trên cổng YBox.vn | https://ybox.vn |
