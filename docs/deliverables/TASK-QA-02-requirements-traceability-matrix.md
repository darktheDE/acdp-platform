# Deliverable: Ma trận truy vết yêu cầu người dùng -> Schema -> API -> Giao diện (`TASK-QA-02`)

| Thuộc tính | Giá trị |
| :--- | :--- |
| **Task ID** | `TASK-QA-02` |
| **Chu kỳ / Phạm vi** | Cycle 08 / TLCN (Phase 1) — Tầng Discovery (`docs/contracts/`, `src/acdp/v2/`) |
| **Nhóm thực hiện** | Đỗ Kiến Hưng (`@darktheDE`) & Nguyễn Văn Quang Duy (`@QuangDuyReal`) |
| **Giảng viên hướng dẫn** | ThS. Trần Quang Khải (Khoa CNTT, Trường ĐH Công nghệ Kỹ thuật TP.HCM — HCM-UTE) |
| **Ngày hoàn thành** | `2026-11-29` |
| **Trạng thái** | `Complete` (Đã kiểm toán tự động 100% đường dẫn thuận và 266 cột trên 3 tầng; `0` trường mồ côi không giải trình) |

---

## 1. Tóm tắt điều hành và ma trận kiểm chứng 3 trục

Trước `TASK-QA-02`, các yêu cầu nghiệp vụ trong [`NT-013`](./NT-013-business-technical-feasibility-review.md) và `24` câu hỏi ưu tiên vừa chuẩn hóa ở [`TASK-QA-03`](./TASK-QA-03-persona-competitor-advisor-validation.md) chưa có bảng ánh xạ 1-1 xuyên suốt từ Persona tới từng cột Silver, Gold, OLTP, endpoint FastAPI và màn hình Next.js. Nhóm đã xây dựng hợp đồng truy vết máy đọc được tại [`docs/contracts/rtm-registry.yaml`](../contracts/rtm-registry.yaml) cùng bộ kiểm toán tự động [`src/acdp/v2/rtm_audit.py`](../../src/acdp/v2/rtm_audit.py) nội soi trực tiếp mã nguồn thực tế.

Kết quả kiểm chứng tự động (lưu vết tại [`qa02-rtm-audit-report.json`](../experiments/data/qa02-rtm-audit-report.json)) xác nhận **100% câu hỏi nghiệp vụ (`24/24` `BQ-01`..`BQ-24`)** và `2` luồng vận hành nền tảng (`US-25`..`US-26`) đều có đường dẫn đầu-cuối tới Gold/OLTP, bao phủ **`30/30` endpoint FastAPI** và **`9/9` màn hình Next.js 16**. Toàn bộ **`266` cột thực tế** (`65` Silver, `146` Gold, `55` OLTP) được phân loại đầy đủ với **`0` trường mồ côi thiếu giải trình**, đồng thời phát hiện `4` điểm cần hiệu chỉnh (`DEPRECATE_OR_FIX`) để bàn giao cho `TASK-BE-01` và `TASK-DQ-12`.

| Trục kiểm chứng | Chuẩn mực và tài liệu đối chiếu | Hiện thực hóa trong ACDP (`TASK-QA-02`) |
| :--- | :--- | :--- |
| **Lý thuyết (RTM & Kimball Bus Matrix)** | **ISO/IEC/IEEE 29148:2018** (*Bidirectional Traceability*), **Gotel & Finkelstein (1994, IEEE ICRE)** (*Pre-RS vs Post-RS Traceability*), **Kimball & Ross (2013)** (*Enterprise Data Warehouse Bus Matrix*). | Truy vết thuận (`Persona/BQ -> Silver -> Gold/OLTP -> API -> UI`), truy vết ngược (`266/266` cột không bỏ sót) và chuẩn hóa Bus Matrix gồm `6` quy trình nghiệp vụ $\times$ `4` Conformed Dimensions. |
| **Thực tiễn (Schema-First & Domain-Driven Analytics)** | Hợp đồng OpenAPI 3.1 + Pydantic v2 DTO (`SPEC-0004`), `openapi-typescript`, DuckDB dry-run SQL assertion trên Gold DDL. | Bộ `rtm_audit.py` nội soi động Silver Arrow Schema, DuckDB Gold `DESCRIBE`, SQLModel metadata, FastAPI `APIRoute` và cây thư mục `apps/web/app/`, kèm chạy thử `19/19` câu SQL bàn giao cho `TASK-DQ-05`. |
| **Người dùng (Persona `P1`–`P3` từ `TASK-QA-03` & `P4` Admin)** | Bảo đảm 100% nhu cầu của Sinh viên tìm thi, Trưởng nhóm ghép đội, Giảng viên duyệt đội và Quản trị viên có dữ liệu đầu ra chính xác. | `21/26` User Story thông suốt tới UI hiện tại; `5/26` Story nhóm `P2` (ghép đội & One-Pager GVHD) đã sẵn sàng dữ liệu nền và gắn rõ đích `TASK-SRV-02/03/04`. |

---

## 2. Kiến trúc truy vết hai chiều và Kimball Bus Matrix

```mermaid
flowchart LR
    subgraph Upstream ["Đầu vào Yêu cầu (TASK-QA-03 & NT-013)"]
        QA03["24 Câu hỏi BQ-01..BQ-24<br/>3 Persona P1, P2, P3 + P4 Admin"]
    end

    subgraph Storage ["Tầng Dữ liệu (266 Cột Đã Kiểm Toán)"]
        SLV["Silver Parquet (65 cột)<br/>competitions(46), prizes(10), stages(9)"]
        GLD["Gold Star Schema (146 cột)<br/>4 dim, 3 fact, 2 bridge, 6 mart"]
        OLTP["PostgreSQL 18 OLTP (55 cột)<br/>6 bảng Auth, Profile, Bookmarks, RAG"]
    end

    subgraph Serving ["Tầng Dịch vụ & Giao diện"]
        API["FastAPI Gateway<br/>30/30 Endpoints & DTOs"]
        UI["Next.js 16 App Router<br/>9/9 Pages (+ /teams/[teamId] Cycle 08)"]
    end

    subgraph Downstream ["Đầu ra Cho Chuỗi Task Sau"]
        DQ05["TASK-DQ-05: 19 Gold SQL Templates<br/>(Dry-run 0 lỗi)"]
        QA07["TASK-QA-07: 6 Câu hỏi RAG Golden QA"]
        BACKLOG["Backlog Sửa Lỗi: deadline_asc & G2-G5"]
    end

    QA03 -->|"Forward 100% (26/26 US)"| SLV & OLTP
    SLV --> GLD
    GLD & OLTP -->|"Backward 0 Orphans"| API --> UI
    GLD --> DQ05
    API --> QA07
    UI -.-> BACKLOG
```

### 2.1. Kimball Enterprise Data Warehouse Bus Matrix

| Mã | Quy trình nghiệp vụ (Business Process) | Grain khai báo | Bảng Fact / Bridge / Mart & OLTP | `dim_competition` | `dim_date` | `dim_domain` | `dim_organizer` |
| :-: | :--- | :--- | :--- | :-: | :-: | :-: | :-: |
| `BP-01` | Công bố & vòng đời cuộc thi | `1` dòng / cuộc thi mỗi mùa giải | `fact_competitions`, `mart_kpi_overview`, `mart_competition_explorer`, `mart_team_and_mode_matrix` | X | X | X | X |
| `BP-02` | Cơ cấu từng hạng giải thưởng | `1` dòng / hạng giải thuộc cuộc thi | `fact_prize_tiers` | X | - | - | - |
| `BP-03` | Tiến độ các vòng thi & mùa vụ | `1` dòng / vòng thi (`Factless Fact`) | `fact_timeline_stages`, `mart_seasonality_academic` | X | X | - | - |
| `BP-04` | Phân loại nhóm lĩnh vực đa trị | `1` dòng / (`competition_sk`, `domain_sk`), trọng số `1/n` | `bridge_competition_domain`, `mart_domain_analytics` | X | - | X | - |
| `BP-05` | Hệ sinh thái BTC & Nhà tài trợ | `1` dòng / (`competition_sk`, `organizer_sk`, `role_type`), trọng số `1/n` | `bridge_competition_organizer`, `mart_organizer_ecosystem` | X | - | - | X |
| `BP-06` | Tương tác người dùng (Ranh giới OLTP) | `1` dòng / tài khoản, phiên, bookmark, hồ sơ, tin nhắn | `users`, `user_sessions`, `saved_competitions`, `user_profiles`, `chat_sessions`, `chat_messages` | Liên kết lỏng `competition_key` | - | - | - |

---

## 3. Ma trận truy vết đầu-cuối (`US-01`..`US-26`)

| `US` | `QA-03` | Persona | Silver (`silver.*`) | Gold / OLTP (`gold.*`, `oltp.*`) | FastAPI Endpoint | Màn hình Next.js | Trạng thái |
| :-: | :-: | :-: | :--- | :--- | :--- | :--- | :-: |
| `US-01` | `BQ-01` | `P1` | `competitions.{competition_key, registration_status, participation_fee, total_prize_vnd, team_size_max}` | `mart_kpi_overview.*` (`8` cột KPI) | `GET /api/v1/analytics/overview` | `/dashboard` | `E2E` |
| `US-02` | `BQ-02` | `P1` | `competitions.{category, registration_status}` | `mart_competition_explorer.{domain_slugs, domain_groups, registration_status}` | `GET /api/v1/competitions` | `/competitions` | `E2E` |
| `US-03` | `BQ-03` | `P1` | `competitions.{participation_fee, mode}` | `mart_competition_explorer.{is_free, mode_canonical}` | `GET /api/v1/competitions` | `/competitions` | `E2E` |
| `US-04` | `BQ-04` | `P1` | `competitions.{registration_deadline, registration_deadline_date}` | `mart_competition_explorer.registration_deadline_raw`, `fact_competitions.reg_deadline_date_sk`, `dim_date.full_date` | `GET /api/v1/competitions` | `/competitions` | `E2E` |
| `US-05` | `BQ-05` | `P1` | `competitions.{total_prize_pool, total_prize_vnd}`, `prizes.is_scholarship` | `mart_competition_explorer.{total_prize_vnd, has_scholarship}` | `GET /api/v1/competitions` | `/competitions` | `E2E` |
| `US-06` | `BQ-06` | `P1` | `prizes.{tier_rank, tier, reward, estimated_value_vnd, is_scholarship}` | `fact_prize_tiers.*`, `mart_competition_explorer.prize_tier_count` | `GET /api/v1/competitions/{competition_key}` | `/competitions/[key]` | `E2E` |
| `US-07` | `BQ-07` | `P1` | `timeline_stages.{stage_order, stage_name, start_date, end_date, description}` | `fact_timeline_stages.*`, `mart_competition_explorer.stage_count` | `GET /api/v1/competitions/{competition_key}` | `/competitions/[key]` | `E2E` |
| `US-08` | `BQ-08` | `P1` | `competitions.{url, summary, challenge_overview}` | `mart_competition_explorer.canonical_url`, `oltp.chat_sessions.*`, `oltp.chat_messages.*` | `POST /api/v1/rag/chat`, `/rag/query`, `/rag/sessions*` | `/copilot` | `E2E` |
| `US-09` | `BQ-09` | `P1` | `competitions.{category, target_audience, eligibility_level}` | `mart_competition_explorer.{domain_slugs, target_audience}` | `GET /api/v1/competitions` | `/competitions`, `/copilot` | `E2E` |
| `US-10` | `BQ-10` | `P1` | `competitions.{competition_key, name}` | `oltp.saved_competitions.*`, `mart_competition_explorer.{mode_canonical, total_prize_vnd}` | `GET/POST/DELETE /api/v1/bookmarks*` | `/bookmarks`, `/competitions/[key]` | `E2E` |
| `US-11` | `BQ-11` | `P2` | `competitions.{team_size_min, team_size_max, team_description, is_team_required, is_individual_allowed}` | `dim_competition.{team_size_min, team_size_max, team_profile}`, `mart_competition_explorer.*` | `GET /api/v1/competitions/{competition_key}` | `/competitions/[key]` | `Cycle 08` |
| `US-12` | `BQ-12` | `P2` | `competitions.{team_size_min, team_size_max, eligibility_level, allowed_majors}` | `mart_competition_explorer.{team_profile, target_audience}` | `GET /api/v1/competitions` | `/competitions` | `Cycle 08` |
| `US-13` | `BQ-13` | `P2` | - | `oltp.users.{full_name, student_or_staff_id}`, `oltp.user_profiles.*` | `GET/PUT /api/v1/profile/me*`, `GET /api/v1/profile/{user_id}*` | `/profile` | `E2E` |
| `US-14` | `BQ-14` | `P2` | `competitions.required_skills` | `oltp.user_profiles.{skills_json, preferred_roles_json}`, `mart_competition_explorer.summary` | `GET /api/v1/profile/me`, `POST /api/v1/rag/chat` | `/profile`, `/copilot` | `Cycle 08` |
| `US-15` | `BQ-15` | `P2` | `competitions.{team_registration_deadline, team_registration_deadline_date}` | `fact_competitions.reg_deadline_date_sk`, `mart_competition_explorer.registration_deadline_raw` | `GET /api/v1/competitions/{competition_key}` | `/competitions/[key]` | `Cycle 08` |
| `US-16` | `BQ-16` | `P2` | `competitions.competition_key` | `dim_competition.{competition_key, name}`, `oltp.saved_competitions.competition_key` | `POST /api/v1/bookmarks` | `/competitions/[key]`, `/bookmarks` | `E2E` |
| `US-17` | `BQ-17` | `P2` | `competitions.{official_rules_url, organizer_contact, requires_advisor}` | `mart_competition_explorer.{name, canonical_url, organizers}`, `oltp.user_profiles.{skills_json, cv_url}` | `GET /api/v1/competitions/{competition_key}`, `/profile/{user_id}` (+ `/teams/{team_id}`) | `/competitions/[key]` (+ `/teams/[teamId]`) | `Cycle 08` |
| `US-18` | `BQ-18` | `P3` | `competitions.{category, total_prize_vnd}` | `mart_domain_analytics.*`, `bridge_competition_domain.allocation_weight` | `GET /api/v1/analytics/overview` | `/dashboard` | `E2E` |
| `US-19` | `BQ-19` | `P3` | `competitions.{event_start_date, registration_deadline_date, event_end_date}` | `mart_seasonality_academic.*`, `dim_date.{quarter, month_name_vi, day_of_month}` | `GET /api/v1/analytics/overview`, `/seasonality` | `/dashboard` | `E2E` |
| `US-20` | `BQ-20` | `P3` | `competitions.{organizers, partners_and_sponsors}` | `mart_organizer_ecosystem.*`, `dim_organizer.organizer_name`, `bridge_competition_organizer.role_type` | `GET /api/v1/analytics/overview` | `/dashboard` | `E2E` |
| `US-21` | `BQ-21` | `P3` | `competitions.{mode, team_size_min, team_size_max}` | `mart_team_and_mode_matrix.*` | `GET /api/v1/analytics/overview` | `/dashboard` | `E2E` |
| `US-22` | `BQ-22` | `P3` | `competitions.{event_start_date, event_end_date}`, `timeline_stages.stage_order` | `fact_competitions.{duration_days, stage_count, prize_tier_count, domain_count}` | `GET /api/v1/competitions/{competition_key}` | `/competitions/[key]` | `E2E` |
| `US-23` | `BQ-23` | `P3` | `competitions.{registration_deadline_date, team_size_max}`, `prizes.tier_rank` | `fact_competitions.{reg_deadline_date_sk, prize_tier_count}`, `dim_competition.team_size_max` | `GET /api/v1/health` | `/admin` | `E2E` |
| `US-24` | `BQ-24` | `P3` | `competitions.{category, mode}` | `mart_domain_analytics`, `mart_team_and_mode_matrix`, `mart_seasonality_academic`, `mart_competition_explorer` | `GET /api/v1/analytics/overview` | `/dashboard` | `E2E` |
| `US-25` | `-` | `P4` | - | `oltp.users.{id, email, role, password_hash, is_active}`, `oltp.user_sessions.*` | `POST /api/v1/auth/{register, login, refresh, logout}`, `GET /me` | `/`, `/login` | `E2E` |
| `US-26` | `-` | `P4` | - | `oltp.users.{id, email, role, is_active, created_at, updated_at}` | `GET /health`, `GET/PATCH /admin/users*`, `/admin/telemetry`, `POST /admin/cache/refresh`, `/admin/docs`, `/admin/openapi.json` | `/admin` | `E2E` |

---

## 4. Benchmark độ phủ và kết quả kiểm toán 266 cột

### 4.1. Thống kê phân loại toàn bộ 266 cột trên 3 tầng dữ liệu

Số liệu đo trực tiếp từ [`rtm_audit.py`](../../src/acdp/v2/rtm_audit.py) chứng minh **0 cột bị bỏ sót** (`unexplained_orphan_columns = []`), bao phủ `30/30` endpoint FastAPI và `9/9` trang Next.js:

| Tầng dữ liệu | Tổng số cột thực tế | `ACTIVE_E2E` | `GOVERNANCE_RETAIN` | `PLANNED_CYCLE_08_09` | `DEPRECATE_OR_FIX` | Cột mồ côi thiếu giải trình |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Silver Parquet (`3` bảng)** | `65` | `35` | `14` | `13` | `3` | **`0`** |
| **Gold Star Schema (`15` thực thể)** | `146` | `110` | `25` | `10` | `1` | **`0`** |
| **PostgreSQL OLTP (`6` bảng)** | `55` | `40` | `14` | `1` | `0` | **`0`** |
| **Tổng toàn hệ thống** | **`266`** | **`185` (`69.5%`)** | **`53` (`19.9%`)** | **`24` (`9.0%`)** | **`4` (`1.5%`)** | **`0` (`0.0%`)** |

### 4.2. Sổ cái giải trình các nhóm cột không đi thẳng tới UI hiện tại

1. **Nhóm `GOVERNANCE_RETAIN` (`53` cột, cố ý giữ cho kỹ thuật DE và Bảo mật)**: Gồm nhóm truy vết nguồn gốc (`source_url`, `bronze_key`, `extracted_at`, `extractor_model`, `schema_version`, `source_batch_file`, `loaded_at`), định danh tách mùa của `TASK-DQ-04` (`season_year`, `natural_key`, `merged_source_urls`), khóa thay thế Kimball (`*_sk`), trọng số chống lặp giải thưởng (`allocation_weight`), và cột bảo mật OLTP (`password_hash`, `refresh_token_hash`, `cv_storage_key`).
2. **Nhóm `PLANNED_CYCLE_08_09` (`24` cột, chuẩn bị sẵn cho Cycle 08/09)**: Gồm các trường Schema v2 đã bóc tách tại Silver chờ nối tiếp lên API/UI gồm nhóm ghép đội `G2–G3` (`is_team_required`, `is_individual_allowed`, `eligibility_level`, `allowed_majors`, `required_skills` cho `TASK-SRV-02/04`), nhóm gửi GVHD `G4` (`official_rules_url`, `organizer_contact`, `requires_advisor`, `team_registration_deadline`, `team_registration_deadline_date` cho `TASK-SRV-03`), nhóm chi tiết giải `G5` (`quantity`, `currency`, `prize_type`), cờ nhắc hạn email (`notify_before_deadline` cho `TASK-SRV-05`), và `5` trường `*_raw` trong `mart_competition_explorer`.
3. **Nhóm `DEPRECATE_OR_FIX` (`4` cột, phát hiện kỹ thuật bàn giao sang `TASK-BE-01` và `TASK-DQ-12`)**:
   - `silver.competitions.registration_deadline_date` & `gold.mart_competition_explorer.registration_deadline_raw`: Trong [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py#L45), tham số sắp xếp `deadline_asc` hiện chạy trên chuỗi văn bản `registration_deadline_raw ASC` thay vì kiểu `DATE`. Với các ngày định dạng `DD/MM/YYYY` (ví dụ `'20/11/2026'` vs `'05/12/2026'`), sắp xếp theo chuỗi sẽ đảo sai thứ tự theo ngày thay vì theo tháng/năm. Khuyến nghị tại `TASK-BE-01` đưa cột `registration_deadline_date` từ Silver vào `mart_competition_explorer` để sắp xếp chuẩn ISO `DATE`.
   - `silver.prizes.competition_name` & `silver.timeline_stages.competition_name`: Hai chuỗi tên lặp lại chỉ dùng để hiển thị thông điệp lỗi trong ODCS `C10`/`C11`; có thể loại bỏ khi migration schema Parquet v2 ở KLTN (`TASK-DQ-12`).

---

## 5. Bàn giao cho chuỗi task kế tiếp (`TASK-DQ-05`, `TASK-QA-07`, `TASK-DQ-02`)

1. **Đầu vào cho `TASK-DQ-05` (Kiểm chứng Gold)**: [`rtm-registry.yaml`](../contracts/rtm-registry.yaml) cung cấp sẵn **`19` mẫu truy vấn `gold_sql_template`** tương ứng với `19/19` câu hỏi Gold từ `TASK-QA-03`. Toàn bộ `19` truy vấn đã chạy kiểm tra dry-run trên DuckDB Gold DDL đạt **`0` lỗi cú pháp hoặc thiếu cột**.
2. **Đầu vào cho `TASK-QA-07` (RAG Golden QA)**: `6` câu hỏi nghiệp vụ định hướng RAG (`US-02`, `US-08`, `US-09`, `US-11`, `US-12`, `US-14`) kèm yêu cầu trích dẫn `canonical_url` trên `mart_competition_explorer`.
3. **Đầu vào cho `TASK-DQ-02` & `TASK-BE-01`**: Ưu tiên kiểm soát độ chính xác trích xuất cho nhóm trường `P0` (`registration_deadline_date`, `team_size_max`, `total_prize_vnd`, `official_rules_url`, `required_skills`) và khắc phục lỗi sắp xếp `deadline_asc`.

---

## 6. Hướng dẫn kiểm thử thủ công, triển khai CLI và kịch bản Demo GVHD

### Kịch bản Demo cho Giảng viên Hướng dẫn

- **Demo nhanh 5 phút**: Mở [`TASK-QA-02-requirements-traceability-matrix-visual-dossier.html`](./TASK-QA-02-requirements-traceability-matrix-visual-dossier.html) để xem 4 thẻ KPI (`100%` `QA-03`, `266` cột, `0` cột mồ côi, `19/19` SQL dry-run), sơ đồ truy vết 2 chiều và biểu đồ phân bổ 4 nhóm trường; sau đó chạy Bước 1 (`pytest` + `ruff`) để chứng minh hệ thống tự động bắt lỗi nếu có cột mới không khai báo trong RTM.
- **Demo chuyên sâu 15 phút**: Chạy Bước 2 (`python -m acdp.v2.rtm_audit --verify`) để đối chiếu trực tiếp toàn bộ `30/30` API endpoints, `9/9` màn hình Next.js, `19/19` câu truy vấn SQL cho `TASK-DQ-05` và chỉ ra phát hiện kỹ thuật `deadline_asc` trên chuỗi `registration_deadline_raw`.

### Bước 1: Chạy bộ kiểm thử tự động và kiểm tra tĩnh (`pytest` + `ruff`)

```powershell
uv run pytest tests/test_rtm_qa02.py tests/test_qa03_persona_validation.py -v ; if ($LASTEXITCODE -eq 0) { uv run ruff check src/acdp/v2/rtm_audit.py tests/test_rtm_qa02.py }
```

Captured Output:

```text
============================= test session starts =============================
platform win32 -- Python 3.11.14, pytest-9.2.0, pluggy-1.7.0 -- D:\Code\final-thesis\acdp-platform\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\Code\final-thesis\acdp-platform
configfile: pyproject.toml
plugins: anyio-4.16.0, langsmith-0.14.17
collecting ... collected 13 items

tests/test_rtm_qa02.py::test_rtm_audit_passes_100_pct_forward_and_zero_orphans PASSED [  7%]
tests/test_rtm_qa02.py::test_kimball_bus_matrix_completeness PASSED      [ 15%]
tests/test_rtm_qa02.py::test_negative_unexplained_orphan_column_fails PASSED [ 23%]
tests/test_rtm_qa02.py::test_negative_invalid_api_or_ui_route_fails PASSED [ 30%]
tests/test_rtm_qa02.py::test_negative_missing_qa03_business_question_fails PASSED [ 38%]
tests/test_rtm_qa02.py::test_negative_broken_gold_sql_template_fails PASSED [ 46%]
tests/test_rtm_qa02.py::test_cli_verify_writes_json_report PASSED        [ 53%]
tests/test_qa03_persona_validation.py::test_qa03_contract_passes_full_schema_and_persona_validation PASSED [ 61%]
tests/test_qa03_persona_validation.py::test_competitor_coverage_thresholds PASSED [ 69%]
tests/test_qa03_persona_validation.py::test_negative_hallucinated_column_fails_validation PASSED [ 76%]
tests/test_qa03_persona_validation.py::test_negative_insufficient_business_questions_fails PASSED [ 84%]
tests/test_qa03_persona_validation.py::test_negative_missing_persona_or_invalid_persona_ref_fails PASSED [ 92%]
tests/test_qa03_persona_validation.py::test_cli_verify_writes_json_report PASSED [100%]

============================= 13 passed in 11.30s =============================
All checks passed!
```

### Bước 2: Chạy bộ kiểm toán RTM hai chiều và xuất báo cáo JSON

```powershell
uv run python -m acdp.v2.rtm_audit --verify --out docs/experiments/data/qa02-rtm-audit-report.json
```

Captured Output:

```text
========================================================================================
TASK-QA-02 REQUIREMENTS TRACEABILITY & ORPHAN FIELD AUDIT (rtm-registry.yaml)
Status: PASSED | Elapsed: 642.70 ms
----------------------------------------------------------------------------------------
User Stories Traced        : 26 (E2E: {'implemented_e2e': 21, 'partial_pending_cycle08': 5})
TASK-QA-03 BQ Coverage     : 24/24 (100.0%)
Kimball Bus Matrix         : 6 processes x 4 conformed dims
Columns Audited (100% Cov) : 266 (Silver=65, Gold=146, OLTP=55)
Unexplained Orphan Columns : 0
Disposition Breakdown      : {'ACTIVE_E2E': 185, 'PLANNED_CYCLE_08_09': 24, 'GOVERNANCE_RETAIN': 53, 'DEPRECATE_OR_FIX': 4}
Disposition by Layer       : {'silver': {'ACTIVE_E2E': 35, 'GOVERNANCE_RETAIN': 14, 'PLANNED_CYCLE_08_09': 13, 'DEPRECATE_OR_FIX': 3}, 'gold': {'ACTIVE_E2E': 110, 'GOVERNANCE_RETAIN': 25, 'PLANNED_CYCLE_08_09': 10, 'DEPRECATE_OR_FIX': 1}, 'oltp': {'ACTIVE_E2E': 40, 'GOVERNANCE_RETAIN': 14, 'PLANNED_CYCLE_08_09': 1, 'DEPRECATE_OR_FIX': 0}}
API & UI Coverage          : 30/30 FastAPI endpoints | 9/9 Next.js pages
Gold SQL Templates Dry-Run : 19 verified (0 errors=True)
========================================================================================
>> [QA-02 RTM REPORT SAVED] -> docs\experiments\data\qa02-rtm-audit-report.json
```

---

## 7. Tài liệu và mã nguồn liên quan

Bộ tạo tác của `TASK-QA-02` gồm hợp đồng [`rtm-registry.yaml`](../contracts/rtm-registry.yaml), mô-đun kiểm toán [`src/acdp/v2/rtm_audit.py`](../../src/acdp/v2/rtm_audit.py), bộ kiểm thử [`tests/test_rtm_qa02.py`](../../tests/test_rtm_qa02.py), báo cáo đo [`qa02-rtm-audit-report.json`](../experiments/data/qa02-rtm-audit-report.json), hồ sơ trực quan [`TASK-QA-02-requirements-traceability-matrix-visual-dossier.html`](./TASK-QA-02-requirements-traceability-matrix-visual-dossier.html), đầu vào [`TASK-QA-03`](./TASK-QA-03-persona-competitor-advisor-validation.md), thư viện trích dẫn [`references.bib`](../academic/references.bib) và sổ cái [`task-registry.md`](../tasks/task-registry.md).

---

## 8. Search Provenance & Verifiable References (`DIR-020`)

Mọi truy vấn `search_web` và URL tham chiếu bên dưới đã được xác minh trong phiên làm việc ngày `2026-11-29`:

| # | Search Query thực thi (`search_web`) | Mục đích kiểm chứng | Nguồn chính thức đã xác minh |
| :-: | :--- | :--- | :--- |
| 1 | `ISO IEC IEEE 29148 requirements traceability matrix RTM Kimball enterprise data warehouse bus matrix data engineering 2024 2025 2026` | Chuẩn hóa ma trận RTM hai chiều và kết nối với Kimball Bus Matrix | https://www.iso.org/standard/72089.html |
| 2 | `"An analysis of the requirements traceability problem" Gotel Finkelstein 1994 IEEE doi 10.1109` | Phân biệt truy vết Pre-RS và Post-RS trong kỹ thuật yêu cầu | https://doi.org/10.1109/ICRE.1994.292398 |
| 3 | `Kimball Group four-step dimensional design process grain surrogate keys referential integrity bridge weighting factor` | Quy chuẩn Kimball Enterprise Bus Matrix và Conformed Dimensions | https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/ |
