# TASK-DQ-05: Kiểm chứng Lớp Vàng (Gold) về Grain, Khóa thay thế, Toàn vẹn Tham chiếu & Đối soát Silver

**Mã công việc:** `TASK-DQ-05` | **Chu kỳ:** Cycle 07 | **Phạm vi:** TLCN (Phase 1)  
**Tác giả:** Đỗ Kiến Hưng & Nguyễn Văn Quang Duy | **Cố vấn khoa học:** ThS. Trần Quang Khải  
**Cập nhật:** 2026-11-29 | **Trạng thái:** Hoàn thành (50/50 Core Checks, 19/19 Gold Business Questions, 8/8 Pytest Mutation & E2E)

---

## Tóm tắt Điều hành

Lớp Vàng (Gold Star Schema) của nền tảng ACDP gồm **15 thực thể Parquet** (`9` bảng Core Star Schema và `6` bảng OBT Data Mart, được chuẩn hóa qua `TASK-GLD-01` và `TASK-GLD-02` tại [`docs/specs/0003-gold-dimensional-modeling-spec.md`](../specs/0003-gold-dimensional-modeling-spec.md)). Tuy nhiên, trước `TASK-DQ-05`, hệ thống chưa có bộ kiểm thử tự động sau build để chứng minh tính đúng đắn về mặt cấu trúc Kimball, khóa ngoại và bảo toàn số liệu từ Lớp Bạc (Silver).

Nhiệm vụ này triển khai động cơ kiểm chứng tự động 5 bộ tại [`src/acdp/v2/gold_validate.py`](../../src/acdp/v2/gold_validate.py) và tích hợp cổng `--verify-integrity` vào [`src/acdp/v2/gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py) mà không cài thêm bất kỳ thư viện ngoài nào (`0` gói pip mới, tuân thủ `DIR-015`). Động cơ kiểm chứng toàn bộ **50 phép kiểm lõi** (`G01`–`G15`, `K01`–`K10`, `R01`–`R13`, `X01`–`X12`), thực thi **19/19 truy vấn SQL nghiệp vụ Gold** khóa cứng từ [`docs/contracts/rtm-registry.yaml`](../contracts/rtm-registry.yaml) (`TASK-QA-02`), kiểm tra **4 view tương thích BI** cũ và đối chiếu đầu ra phục vụ trực tiếp với [`src/acdp/api/services/gold_queries.py`](../../src/acdp/api/services/gold_queries.py).

**Kết quả thực nghiệm chính (Phương án A chỉ đọc trên R2 + kiểm thử E2E & đột biến):**

1. **Kiểm toán chỉ đọc Cloudflare R2 (`s3://acdp-lakehouse/silver+gold`):** Đạt **50/50 Core Checks**, **19/19 Gold Business Questions**, **4/4 Legacy BI Views** trong `1475.15 ms` (lần chạy CLI thứ hai qua `--verify-integrity`: `1489.93 ms`). Đối soát `24` cuộc thi, `90` hạng giải thưởng, `89` mốc thời gian; tổng quỹ giải thưởng trên Silver, `fact_competitions`, `mart_kpi_overview` và `mart_competition_explorer` khớp chính xác **`6,997,591,840 VND`** (`0.00 VND` sai lệch). Sai lệch làm tròn trên `bridge_competition_domain` là `0.00 VND` và trên `mart_organizer_ecosystem` (hàm `ROUND(SUM(...), 2)`) là `0.08 VND`, nằm hoàn toàn dưới ngưỡng `<= 1.0 VND` (`SPEC-0003 EC-G1`).
2. **Kiểm thử đầu-cuối sau Entity Resolution (`tests/fixtures/dq04/multi_source_and_season_batch.json`):** `16` bản ghi thô hợp nhất thành `12` thực thể (`12` `dim_competition`, `12` `fact_competitions`, `29` `dim_date`, `15` cạnh lĩnh vực, `16` cạnh ban tổ chức) trong `601.01 ms`, đạt **50/50 Core Checks** và **19/19 Business Questions**, bảo toàn `180,000,000 VND`.
3. **Kiểm thử đột biến dữ liệu (`tests/test_gold_integrity_dq05.py`):** **8/8 kịch bản pytest PASSED** trong `13.61 s`, bắt sống mọi lỗi bơm vào Parquet: trùng lặp grain (`G01`, `G06`, `G08`), khóa ngoại `NULL` / sai enum / xóa Unknown Member `-1` (`K01`, `K03`, `K04`), hồi quy mô hình Kimball A1/A2/A4 (`K06`, `K07`, `K08`), khóa ngoại mồ côi trên cả 5 bảng Fact/Bridge (`R01`, `R03`, `R06`–`R08`, `R10`–`R13`) và lệch tổng giải thưởng/đếm dòng Silver (`K09`, `X01`, `X04`–`X07`, `X10`).

*Tài liệu trực quan tương tác:* [TASK-DQ-05-gold-integrity-and-reconciliation-visual-dossier.html](./TASK-DQ-05-gold-integrity-and-reconciliation-visual-dossier.html)

---

## 1. Bối cảnh và Kiểm chứng Ba trục

| Trục kiểm chứng | Chuẩn tham chiếu & cơ sở | Ánh xạ triển khai trong `TASK-DQ-05` | Tệp / Bằng chứng thực thi |
| :--- | :--- | :--- | :--- |
| **Lý thuyết (Theory)** | Quy trình thiết kế chiều 4 bước Kimball (chọn quy trình nghiệp vụ, khai báo grain, xác định dimensions & surrogate keys, xác định facts & toàn vẹn tham chiếu) | Bộ kiểm tra `G01`–`G15` khóa chặt grain của 15 thực thể Gold; `K01`–`K10` kiểm soát khóa thay thế dương + Unknown Member `-1` và bất biến A1/A2/A4; `R01`–`R13` rà soát 13 cạnh khóa ngoại bằng `LEFT JOIN` phát hiện bản ghi mồ côi | [`src/acdp/v2/gold_validate.py`](../../src/acdp/v2/gold_validate.py) (`_run_suite_grain`, `_run_suite_sk_kimball`, `_run_suite_referential_integrity`) |
| **Thực tiễn (Practice)** | Các bài kiểm thử chuẩn công nghiệp của `dbt` & `dbt-utils` (`unique`, `not_null`, `relationships`, `accepted_values`, `unique_combination_of_columns`, `dbt_utils.equal_rowcount`) | Cài đặt thuần bằng DuckDB SQL ngay trên Parquet với 0 gói phụ thuộc mới; ánh xạ 1-1 cột `dbt_equivalent` cho từng check và kiểm chứng qua tiêm lỗi đột biến lên Parquet thực | [`tests/test_gold_integrity_dq05.py`](../../tests/test_gold_integrity_dq05.py) (8 tests, `0` skipped) |
| **Người dùng (User)** | Truy vết yêu cầu đầu-cuối `TASK-QA-02` (`19` SQL Gold trong `rtm-registry.yaml`) và hợp đồng đọc của API FastAPI `gold_queries.py` | Suite `X12` đối chiếu trực tiếp phản hồi của `fetch_analytics_overview`, `fetch_seasonality`, `fetch_competitions`, `fetch_competition_detail`, `check_competition_name`, `fetch_gold_metadata_map` với Gold Marts; Suite 5 chạy đủ 19/19 SQL nghiệp vụ Gold | [`docs/contracts/rtm-registry.yaml`](../contracts/rtm-registry.yaml), [`docs/experiments/data/dq05-r2-live-audit-report.json`](../experiments/data/dq05-r2-live-audit-report.json) |

---

## 2. Kiến trúc Động cơ Kiểm chứng 5 Bộ và Đồ thị 13 Cạnh Tham chiếu

Động cơ `src/acdp/v2/gold_validate.py` nạp đồng bộ 3 bảng Silver (`competitions`, `prizes`, `timeline_stages`) và toàn bộ 15 thực thể Gold (`9` Core + `6` Mart) vào phiên DuckDB `:memory:` (qua thư mục cục bộ hoặc qua DuckDB `httpfs` đối với R2 chỉ đọc), sau đó thực thi tuần tự 5 bộ kiểm thử:

```mermaid
flowchart LR
    subgraph Silver["Lớp Bạc (3 bảng Silver Parquet)"]
        SC["silver_competitions"]
        SP["silver_prizes"]
        ST["silver_timeline_stages"]
    end

    subgraph CoreFact["Core Facts & Bridges (5 bảng)"]
        FC["fact_competitions (1:1)"]
        FP["fact_prize_tiers (1:N)"]
        FT["fact_timeline_stages (1:N)"]
        BD["bridge_competition_domain (M:N)"]
        BO["bridge_competition_organizer (M:N)"]
    end

    subgraph CoreDim["Core Dimensions (4 bảng)"]
        DC["dim_competition"]
        DD["dim_date (incl. -1)"]
        DDM["dim_domain (incl. -1)"]
        DO["dim_organizer"]
    end

    subgraph Marts["OBT Data Marts & BI (6 Marts + 4 Views)"]
        M6["6 mart_*.parquet + 4 BI Views"]
        API["FastAPI gold_queries.py & 19 BQ SQL"]
    end

    FC -->|"R01 (1:1)"| DC
    FC -->|"R02..R05 (4 role-playing dates)"| DD
    FP -->|"R06"| DC
    FT -->|"R07"| DC
    FT -->|"R08..R09 (stage start/end)"| DD
    BD -->|"R10"| DC
    BD -->|"R11"| DDM
    BO -->|"R12"| DC
    BO -->|"R13"| DO

    Silver -->|"X01..X11 Đối soát số dòng, EXCEPT & Quỹ giải"| CoreFact
    CoreFact -->|"X07..X09, X12 Bảo toàn tổng & API Parity"| Marts
    DC -->|"G01..G15 Grain"| M6
```

### 2.1 Mô tả chi tiết 5 bộ kiểm thử

1. **Suite 1 (Grain & Uniqueness, `G01`–`G15`, 15 checks):** Kiểm tra số lượng bản ghi trùng lặp tại khóa grain khai báo của tất cả 15 bảng Gold (4 Dim, 3 Fact, 2 Bridge, 6 Mart). Ví dụ `fact_prize_tiers` phải duy nhất trên cả `prize_tier_sk` lẫn `(competition_sk, tier_rank)`; `bridge_competition_organizer` phải duy nhất trên `(competition_sk, organizer_sk, role_type)`.
2. **Suite 2 (Surrogate Keys & Kimball Invariants, `K01`–`K10`, 10 checks):**
   - `K01`–`K03`: Toàn bộ PK/FK trên 9 bảng Core không được `NULL`; surrogate key dạng tuần tự phải `>= 1`, khóa ngày thuộc dạng `YYYYMMDD` (`19000101`–`21001231`) hoặc `-1`; `dim_date` và `dim_domain` bắt buộc chứa Unknown Member `-1`.
   - `K04`–`K05`: Kiểm tra `accepted_values` cho `mode_canonical`, `team_profile`, `status`, `role_type`, `tier_category`, `academic_term`; các cột định lượng không âm và `duration_days = event_end - event_start >= 0`.
   - `K06`–`K08`: Rà soát chống hồi quy các quyết định sửa mô hình từ `TASK-GLD-01`/`TASK-GLD-02`: A1 (không có `team_size_min`/`max`/`is_team_required` trên `fact_competitions`), A2 (`dim_competition` đạt 1NF không chứa cột mảng hoặc chuỗi dài `overview`), A4 (đúng 15 tệp Gold hợp lệ, không sót tệp cũ `gold_*.parquet`).
   - `K09`–`K10`: Trọng số phân bổ ở `bridge_competition_domain` và `bridge_competition_organizer` luôn nằm trong `(0, 1.0]` và tổng theo từng cuộc thi bằng `1.0` (`tolerance <= 1e-4`).
3. **Suite 3 (Referential Integrity, `R01`–`R13`, 13 checks):** Dùng `LEFT JOIN` đối với cả 13 cạnh khóa ngoại từ `fact_competitions` (5 cạnh: `dim_competition` + 4 cột ngày đóng vai trò), `fact_prize_tiers` (1 cạnh), `fact_timeline_stages` (3 cạnh), `bridge_competition_domain` (2 cạnh) và `bridge_competition_organizer` (2 cạnh). Yêu cầu `0` bản ghi mồ côi.
4. **Suite 4 (Silver-to-Gold Reconciliation & API Parity, `X01`–`X12`, 12 checks):**
   - `X01`–`X04`: Đối chiếu đồng bộ số dòng Silver vs Gold (`competitions`, `prizes`, `timeline_stages`) và đối xứng tập khóa `competition_key` bằng phép toán tập hợp `EXCEPT` hai chiều.
   - `X05`–`X10`: Bảo toàn quỹ giải thưởng `total_prize_vnd` từng cuộc thi và toàn cục (`0.00 VND` sai lệch tại `fact_competitions`, `mart_kpi_overview`, `mart_competition_explorer`), bảo toàn cộng tính trên `mart_seasonality_academic`, `mart_team_and_mode_matrix`, trọng số hai bảng Bridge (`<= 1.0 VND`), và tổng từng hạng giải giữa `silver.prizes` và `fact_prize_tiers`.
   - `X11`–`X12`: Kiểm tra khớp 5 bộ đếm con (`prize_tier_count`, `stage_count`, `domain_count`, `organizer_count`, `sponsor_count`) và gọi trực tiếp 6 hàm đọc trên [`src/acdp/api/services/gold_queries.py`](../../src/acdp/api/services/gold_queries.py) với thư mục Parquet tạm để chứng minh tầng phục vụ API đọc cùng dữ liệu và không lệch tổng.
5. **Suite 5 (Business Questions, `19` SQL từ `TASK-QA-02` + `4` Legacy BI Views):** Tải trực tiếp các `gold_sql_template` từ [`docs/contracts/rtm-registry.yaml`](../contracts/rtm-registry.yaml), loại bỏ chú thích SQL mở đầu, thực thi qua DuckDB và xác minh cột kết quả khác rỗng cùng 4 view `gold_category_summary`, `gold_mode_distribution`, `gold_seasonality`, `gold_top_prizes`.

---

## 3. Benchmark thực nghiệm và kết quả kiểm chứng

Dữ liệu thực nghiệm dưới đây được ghi nhận trực tiếp từ các lần chạy thực tế lưu tại `docs/experiments/data/dq05-r2-live-audit-report.json`, `docs/experiments/data/dq05-e2e-fixture-report.json` và `docs/experiments/data/dq05-benchmark-results.json`.

### 3.1 Tổng hợp kiểm chứng trên Live R2, Fixture E2E và Tải mở rộng

| Nguồn kiểm chứng | Chế độ | Số thực thể (Silver / Fact / Domains / Orgs) | Tổng quỹ giải Silver vs Gold Fact (VND) | Sai số Bridge Domain / Organizer (VND) | Core Checks | QA-02 Gold BQ | Legacy Views | Thời gian |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Live Cloudflare R2 (`s3://acdp-lakehouse`) | `r2_read_only` | `24` / `24` / `6` / `76` (`90` giải, `89` mốc) | `6,997,591,840` vs `6,997,591,840` (`0.00`) | `0.00` / `0.08` | `50/50 PASS` | `19/19 PASS` | `4/4 PASS` | `1475.15 ms` |
| Fixture E2E sau ER (`multi_source_and_season_batch.json`) | `e2e_post_er_fixture` | `12` / `12` / `6` / `12` (`1` giải, `1` mốc) | `180,000,000` vs `180,000,000` (`0.00`) | `0.00` / `0.01` | `50/50 PASS` | `19/19 PASS` | `4/4 PASS` | `601.01 ms` |
| Synthetic Scale `10` | `benchmark` | `10` / `10` (`20` giải, `20` mốc) | Khớp 100% | `<= 1.0` | `50/50 PASS` | `19/19 PASS` | `4/4 PASS` | Build `1305.16 ms` / Validate `631.42 ms` |
| Synthetic Scale `24` | `benchmark` | `24` / `24` (`48` giải, `48` mốc) | Khớp 100% | `<= 1.0` | `50/50 PASS` | `19/19 PASS` | `4/4 PASS` | Build `741.58 ms` / Validate `625.49 ms` |
| Synthetic Scale `100` | `benchmark` | `100` / `100` (`200` giải, `200` mốc) | Khớp 100% | `<= 1.0` | `50/50 PASS` | `19/19 PASS` | `4/4 PASS` | Build `2232.10 ms` / Validate `638.01 ms` |
| Synthetic Scale `500` | `benchmark` | `500` / `500` (`1000` giải, `1000` mốc) | Khớp 100% | `<= 1.0` | `50/50 PASS` | `19/19 PASS` | `4/4 PASS` | Build `7839.57 ms` / Validate `401.40 ms` |

> **Giải thích kỹ thuật về sai lệch `0.08 VND` trên `mart_organizer_ecosystem`:** Tổng giải thưởng thô tại Silver và `fact_competitions` là số nguyên tuyệt đối (`6,997,591,840 VND`, chênh lệch `0.00 VND`). Tuy nhiên, tại bảng mart `mart_organizer_ecosystem`, câu lệnh `ROUND(SUM(allocated_prize_vnd), 2)` cộng gộp trọng số chia đều `1/N` của `76` đơn vị tổ chức dẫn đến sai số làm tròn dấu phẩy động tích lũy `0.08 VND` (`6,997,591,840.080004 VND`), tức `0.0000000011%` trên quỹ gần `7 tỷ VND` và hoàn toàn thỏa mãn quy chuẩn `EC-G1 (<= 1.0 VND)`. Ở quy mô `500` cuộc thi (`1000` giải thưởng, `1000` mốc thời gian), động cơ kiểm chứng vẫn giữ nguyên thời gian chạy dưới `0.65 s` (`401.40 ms` ở lần `500` nhờ bộ nhớ đệm hệ điều hành khi tuần tự qua các mốc).

### 3.2 Kết quả Kiểm thử Pytest & Tiêm lỗi Đột biến (Mutation Matrix)

| Tên hàm test (`tests/test_gold_integrity_dq05.py`) | Lỗi tiêm vào Parquet / Kịch bản | Mã kiểm tra kỳ vọng bị bắt (`FAIL`) | Kết quả thực tế |
| :--- | :--- | :--- | :--- |
| `test_e2e_post_er_fixture_passes_all_5_suites` | Batch sau ER `16 -> 12` sạch hoàn toàn (`DQ04_FIXTURE`) | Không lỗi (`50/50` + `19/19`) | `PASS` |
| `test_valid_silver_batch_edge_cases_pass_all_5_suites` | Batch biên hợp lệ `5` cuộc thi (`DQ03_VALID_FIXTURE`, có hạng giải rỗng & Unknown Member `-1`) | Không lỗi (`50/50` + `19/19`) | `PASS` |
| `test_mutation_duplicate_grain_detected` | Nhân đôi 1 dòng trong `dim_competition`, `fact_prize_tiers`, `bridge_competition_domain` | `G01`, `G06`, `G08` | `PASS` (bắt đúng) |
| `test_mutation_null_sk_and_bad_enum_and_missing_unknown_member` | Gán `NULL` cho `reg_deadline_date_sk`, đổi mode thành `'Remote'`, xóa dòng `-1` ở `dim_date` | `K01`, `K03`, `K04` | `PASS` (bắt đúng) |
| `test_mutation_kimball_a1_a2_a4_regressions` | Thêm lại `team_size_max` vào `fact_competitions`, thêm mảng `organizers` vào `dim_competition`, tạo file rác `gold_top_prizes.parquet` | `K06`, `K07`, `K08` | `PASS` (bắt đúng) |
| `test_mutation_orphan_foreign_keys_all_tables` | Chèn `date_sk=20991231`, `competition_sk=9999`, `domain_sk=99`, `organizer_sk=9999` vào đủ 5 bảng Fact/Bridge | `R01`, `R03`, `R06`, `R07`, `R08`, `R10`–`R13` | `PASS` (bắt đúng) |
| `test_mutation_silver_gold_reconciliation_and_bridge_drift` | Xóa 1 cuộc thi ở Dim/Fact, cộng `+50,000 VND`, đổi `allocation_weight=0.8`, cộng `+100,000 VND` mart domain, cộng `+10,000 VND` tier | `K09`, `X01`, `X04`–`X07`, `X10` | `PASS` (bắt đúng) |
| `test_cli_e2e_fixture_and_corrupted_local_exit_codes` | Chạy CLI `--audit-e2e-fixture` (exit `0`) và `--audit-local` trên thư mục hỏng (exit `1`) | Exit `0` và Exit `1` | `PASS` |

### 3.3 Tổng kết Thực thi 19 Câu hỏi Nghiệp vụ Gold (`TASK-QA-02`) trên Dữ liệu R2 Live

| Mã User Story / BQ | Persona | Nội dung nghiệp vụ (tóm tắt) | Số dòng trả về (R2) | Độ trễ (ms) | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `US-01` (`BQ-01`) | `P1` | Xem KPI tổng quan số cuộc thi đang mở, tỷ lệ miễn phí và tổng quỹ giải | `1` | `1.230` | `PASS` |
| `US-02` (`BQ-02`) | `P1` | Lọc danh sách cuộc thi theo lĩnh vực AI & Khoa học Dữ liệu | `22` | `2.337` | `PASS` |
| `US-03` (`BQ-03`) | `P1` | Tìm cuộc thi miễn phí tổ chức Online hoặc Hybrid | `16` | `1.969` | `PASS` |
| `US-04` (`BQ-04`) | `P1` | Sắp xếp và theo dõi các cuộc thi sắp đóng hạn đăng ký | `18` | `4.110` | `PASS` |
| `US-05` (`BQ-05`) | `P1` | Xếp hạng cuộc thi theo tổng quỹ giải thưởng và hỗ trợ học bổng | `10` | `3.459` | `PASS` |
| `US-06` (`BQ-06`) | `P1` | Xem cơ cấu chi tiết từng hạng giải thưởng của một cuộc thi | `90` | `10.082` | `PASS` |
| `US-07` (`BQ-07`) | `P1` | Theo dõi lịch trình từng vòng thi chi tiết của cuộc thi | `89` | `3.365` | `PASS` |
| `US-09` (`BQ-09`) | `P1` | Tìm cuộc thi An toàn Thông tin hoặc IoT phù hợp sinh viên đại học | `5` | `1.861` | `PASS` |
| `US-10` (`BQ-10`) | `P1` | Lưu cuộc thi quan tâm và đồng bộ trạng thái giải thưởng từ Gold | `24` | `0.915` | `PASS` |
| `US-11` (`BQ-11`) | `P2` | Kiểm tra quy mô đội tối thiểu/tối đa và khả năng thi cá nhân | `24` | `1.575` | `PASS` |
| `US-12` (`BQ-12`) | `P2` | Tìm cuộc thi phù hợp nhóm nhỏ 2 đến 4 sinh viên ngành CNTT/KTDL | `10` | `1.528` | `PASS` |
| `US-16` (`BQ-16`) | `P2` | Xác thực khóa `competition_key` tồn tại trên Gold trước khi lưu/tạo đội OLTP | `24` | `0.741` | `PASS` |
| `US-18` (`BQ-18`) | `P3` | Phân tích số cuộc thi và quỹ giải thưởng theo 5 nhóm lĩnh vực không cộng trùng | `5` | `1.447` | `PASS` |
| `US-19` (`BQ-19`) | `P3` | Theo dõi mùa vụ cuộc thi theo tháng và học kỳ HK1/HK2/Hè HCM-UTE | `11` | `1.702` | `PASS` |
| `US-20` (`BQ-20`) | `P3` | Xếp hạng Ban tổ chức và Nhà tài trợ tích cực theo phân khúc tổ chức | `20` | `2.705` | `PASS` |
| `US-21` (`BQ-21`) | `P3` | Phân tích phân bố cuộc thi theo hình thức thi đấu và quy mô đội | `11` | `1.549` | `PASS` |
| `US-22` (`BQ-22`) | `P3` | Thống kê thời lượng diễn ra cuộc thi và số lượng vòng thi trung bình | `1` | `1.052` | `PASS` |
| `US-23` (`BQ-23`) | `P3` | Kiểm tra thẻ điểm DataOps về tỷ lệ thiếu hạn nộp (`-1`) và thiếu giải thưởng | `1` | `2.360` | `PASS` |
| `US-24` (`BQ-24`) | `P3` | Truy vấn nhất quán 4 view tương thích BI trên MotherDuck Lite và Metabase | `10` | `2.121` | `PASS` |

*(5 User Story còn lại `US-08`, `US-13`, `US-14`, `US-15`, `US-17` thuộc nhóm RAG Qdrant và Web OLTP PostgreSQL 18, không đọc từ Gold nên được loại trừ có chủ đích trong tập `19` SQL Gold theo `TASK-QA-02`.)*

---

## 4. Hướng dẫn Kiểm thử Thủ công & Kịch bản Demo cho GVHD (Runbook)

### 4.1 Tiền điều kiện & Danh sách tệp liên quan

- Môi trường Python `3.13+` đồng bộ qua `uv sync` (không cài thêm gói ngoài).
- Tệp `.env` hợp lệ chứa thông tin đọc chỉ đọc Cloudflare R2 (`R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME=acdp-lakehouse`) cho bước kiểm toán R2 live; các bước fixture và pytest chạy hoàn toàn offline.

### 4.2 Kịch bản Demo 5 phút và 15 phút cho Giảng viên Hướng dẫn

| Mốc thời gian | Bước thực hành | Lệnh thực thi | Kết quả kỳ vọng |
| :--- | :--- | :--- | :--- |
| **00:00 – 01:30** | Chạy kiểm thử tự động pytest (E2E + 5 bài tiêm lỗi đột biến + CLI exit code) | `uv run pytest tests/test_gold_integrity_dq05.py -v` | `8 passed` trong ~`13.6s`, 0 skipped |
| **01:30 – 03:00** | Chạy kiểm chứng chỉ đọc trên dữ liệu Gold live tại Cloudflare R2 | `uv run python src/acdp/v2/gold_star_schema.py --verify-integrity` | `50/50 PASSED`, `19/19 QA-02 Gold BQ`, `4/4 Legacy BI Views` |
| **03:00 – 05:00** | Chạy luồng build + kiểm chứng từ fixture sau ER (`16 -> 12`) và mở báo cáo HTML | `uv run python -m acdp.v2.gold_validate --audit-e2e-fixture tests/fixtures/dq04/multi_source_and_season_batch.json` | `50/50 PASSED`, quỹ giải `180,000,000 VND`, xem đồ thị tương tác trên dossier HTML |
| **05:00 – 15:00 (Mở rộng)** | Chạy benchmark mở rộng quy mô `10 -> 500` cuộc thi và kiểm tra toàn bộ cổng giao nộp `DIR-024` | `uv run python -m acdp.v2.gold_validate --benchmark` | Độ trễ validation `< 650 ms` từ `10` đến `500` cuộc thi; `check_delivery_package.py` đạt `7/7 PASS` |

### 4.3 Kết quả Đầu ra Thực tế Đã Ghi nhận (Verbatim Outputs)

**1. Kiểm toán trực tiếp trên Cloudflare R2 qua `gold_star_schema.py --verify-integrity`:**

```text
==============================================================================================
TASK-DQ-05 GOLD INTEGRITY, REFERENTIAL & SILVER RECONCILIATION (s3://acdp-lakehouse/silver+gold)
Mode: r2_read_only | Status: PASSED | Elapsed: 1489.93 ms
Counts: {'silver_competitions': 24, 'silver_prizes': 90, 'silver_timeline_stages': 89, 'dim_competition': 24, 'dim_date': 106, 'dim_domain': 6, 'dim_organizer': 76, 'fact_competitions': 24, 'fact_prize_tiers': 90, 'fact_timeline_stages': 89, 'bridge_competition_domain': 51, 'bridge_competition_organizer': 76, 'mart_kpi_overview': 1, 'mart_domain_analytics': 5, 'mart_seasonality_academic': 11, 'mart_organizer_ecosystem': 76, 'mart_team_and_mode_matrix': 11, 'mart_competition_explorer': 24}
Reconciliation: {'silver_prize_sum_vnd': 6997591840, 'gold_fact_prize_sum_vnd': 6997591840, 'kpi_prize_sum_vnd': 6997591840, 'domain_bridge_sum_vnd': 6997591840.0, 'domain_bridge_drift_vnd': 0.0, 'org_bridge_sum_vnd': 6997591840.080004, 'org_bridge_drift_vnd': 0.08}
----------------------------------------------------------------------------------------------
Core Checks : 50/50 PASSED | Failed=0
QA-02 Gold BQ: 19/19 PASSED | Legacy BI Views=4/4
==============================================================================================
```

**2. Benchmark mở rộng quy mô (`uv run python -m acdp.v2.gold_validate --benchmark --out docs/experiments/data/dq05-benchmark-results.json`):**

```text
==============================================================================================
TASK-DQ-05 GOLD VALIDATION SCALING BENCHMARK (10 -> 500 COMPETITIONS)
----------------------------------------------------------------------------------------------
 Scale | Prizes | Stages |  Build(ms) | Validate(ms) |    Core | QA-02 BQ
----------------------------------------------------------------------------------------------
    10 |     20 |     20 |    1305.16 |       631.42 |  50/50  |  19/19  
    24 |     48 |     48 |     741.58 |       625.49 |  50/50  |  19/19  
   100 |    200 |    200 |    2232.10 |       638.01 |  50/50  |  19/19  
   500 |   1000 |   1000 |    7839.57 |       401.40 |  50/50  |  19/19  
==============================================================================================
```

**3. Kiểm thử tự động pytest (`uv run pytest tests/test_gold_integrity_dq05.py -v`):**

```text
8 passed in 13.61s
```

---

## 5. Phạm vi Hạn chế và Bước tiếp theo (`TASK-DQ-06`)

- Bộ kiểm thử hiện tại xác minh tính toàn vẹn sau khi build tại một thời điểm (point-in-time snapshot) và chạy kiểm toán chỉ đọc trên R2 theo Phương án A nhằm bảo vệ bản Gold đang phục vụ web/BI; khi tích hợp bản vá hợp nhất `TASK-DQ-04` (`26 -> 23`) vào batch build mới trên R2, cần chạy `gold_star_schema.py --verify-integrity` sau bước build.
- Nhiệm vụ kế tiếp **`TASK-DQ-06` (Lineage, Run Manifest & Kiểm thử Idempotency End-to-End)** sẽ tiêu thụ báo cáo JSON đầu ra của `TASK-DQ-05` (`GoldValidationReport`) làm cổng xác nhận cuối trong Run Manifest sau mỗi lần chạy lại pipeline `2` lần liên tiếp.

---

## 6. Nguồn Tìm kiếm và Tài liệu Tham khảo (Search Provenance & References)

| Truy vấn tìm kiếm (`search_web`) | Nguồn xác thực trực tiếp (Canonical URL) | Nội dung áp dụng vào `TASK-DQ-05` |
| :--- | :--- | :--- |
| `kimball group dimensional modeling techniques 4 step process surrogate keys` | [Kimball Dimensional Modeling Techniques](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/) | Khai báo grain 15 thực thể Gold, surrogate key dương và hàng Unknown Member `-1` ngăn `NULL` join |
| `dbt docs data tests unique not_null relationships` | [dbt Documentation — Add data tests to your DAG](https://docs.getdbt.com/docs/build/data-tests) | Thiết kế 4 test lõi `unique`, `not_null`, `relationships`, `accepted_values` bằng DuckDB SQL |
| `github dbt-labs dbt-utils equal_rowcount equality unique_combination_of_columns` | [dbt-labs/dbt-utils Repository](https://github.com/dbt-labs/dbt-utils) | Thiết kế `unique_combination_of_columns` cho bảng Fact/Bridge/Mart và `equal_rowcount` / `EXCEPT` đối soát Silver-Gold |
| `duckdb docs parquet overview sql read_parquet` | [DuckDB Parquet Overview](https://duckdb.org/docs/stable/data/parquet/overview) | Truy vấn không sao chép qua `read_parquet` và `httpfs` đối với tệp Parquet ZSTD trên R2 và cục bộ |
