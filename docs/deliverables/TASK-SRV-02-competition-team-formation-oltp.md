# DELIVERABLE: Hệ thống Tạo Đội & Xin Tham Gia Đội trên từng Cuộc thi (Thuần OLTP — Không AI)

> **Task ID**: `TASK-SRV-02` | **Cycle**: Cycle 08 / TLCN (Phase 1) | **Owner**: Do Kien Hung | **Date**: 2026-11-29 | **Type**: System Feature (Pure OLTP ACID + DuckDB Gold + FastAPI + Next.js 16) | **Status**: Integrated into Codebase

---

## 1. Executive Summary & Objective

Sinh viên tìm đồng đội dự thi học thuật thường phải đăng bài rải rác trên các nhóm mạng xã hội, thiếu thông tin năng lực chuẩn hóa và khó kiểm soát giới hạn thành viên theo thể lệ từng cuộc thi. `TASK-SRV-02` triển khai quy trình tạo đội, xin gia nhập và xét duyệt thành viên thuần OLTP ngay trên trang chi tiết cuộc thi (`/competitions/[key]`), tuyệt đối không gọi mô hình AI hoặc vector search.

Toàn bộ dữ liệu đội thi và trạng thái thành viên lưu trong hai bảng mới trên PostgreSQL (`competition_teams` và `team_memberships`), liên kết lỏng tới Gold Layer qua `competition_key` (SHA-256) và kiểm định trần quy mô đội `team_size_max` trực tiếp từ `mart_competition_explorer`. Mức độ đồng thời được bảo vệ ở cấp độ cơ sở dữ liệu bằng khóa mức hàng `SELECT ... FOR UPDATE` kết hợp Partial Unique Index `uq_one_approved_team_per_user_competition`.

---

## 2. Research Findings / Technical Results

### 2.1. Thiết kế Schema OLTP (`PG 17+` Parity) & Ràng buộc ACID

Hai bảng mới trong [`models.py`](../../src/acdp/api/db/models.py) nâng tổng số bảng OLTP của nền tảng từ 6 lên 8 bảng (`82` cột được audit 100% trong RTM):

| Bảng OLTP | Khóa & Ràng buộc Toàn vẹn | Cơ chế Bảo vệ Đồng thời (ACID) |
| :--- | :--- | :--- |
| `competition_teams` (15 cột) | `UNIQUE(competition_key, name)`, `CHECK(max_members BETWEEN 2 AND 20)`, `CHECK(status IN ('recruiting', 'full', 'closed'))` | Khóa hàng `with_for_update()` trước mọi thao tác duyệt thành viên, rời đội hoặc đổi sĩ số tối đa |
| `team_memberships` (12 cột) | `FK team_id ON DELETE CASCADE`, `UNIQUE(team_id, user_id)`, `CHECK(status IN ('pending', 'approved', 'rejected', 'withdrawn', 'removed'))` | Partial Unique Index `UNIQUE (user_id, competition_key) WHERE status = 'approved'` chặn tuyệt đối 1 sinh viên nằm trong 2 đội cùng cuộc thi |

### 2.2. Quy tắc Quy mô Đội từ Gold Layer (`mart_competition_explorer`)

Hàm `fetch_competition_team_constraints()` trong [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py) đọc thông tin `team_size_min`, `team_size_max`, `team_profile` từ DuckDB (qua `GoldMartsTTLCache`) **trước** khi mở khóa hàng PostgreSQL để tránh giữ lock qua bước truy vấn ngoài:

| Phân loại Cuộc thi trên Gold | Ví dụ Thực tế (24 cuộc thi) | Hành vi Backend & Giao diện |
| :--- | :--- | :--- |
| **Thi cá nhân (`team_size_max == 1`)** | `Code Tour 2026` | Trả `is_solo_only = true`; `POST /teams` chặn với HTTP `400`; UI ẩn nút tạo đội và hiển thị thông báo thi cá nhân |
| **Có trần rõ ràng (`team_size_max >= 2`)** | `AI Arena` (`2–3`), `Datathon` (`1–4`), `Zalo AI` (`1–5`), `Data for Life` (`3–10`) | Đội trưởng chọn `max_members` trong `[2, team_size_max]`; mặc định gán bằng `team_size_max` |
| **Chưa công bố trần (`team_size_max IS NULL`)** | `DATATHON 2026`, `LotusHacks`, `NAVER Vietnam AI Hackathon` | Áp trần an toàn hệ thống `10` thành viên (mặc định `4`), cho phép chọn `2..10` kèm ghi chú minh bạch trên UI |

### 2.3. Hợp đồng API (9 Endpoints) & Biên giới Quyền riêng tư

Router [`teams.py`](../../src/acdp/api/routers/teams.py) công bố 9 endpoints dưới `/api/v1`:

| Method & Path | Auth | Quy tắc Nghiệp vụ & Quyền riêng tư |
| :--- | :---: | :--- |
| `GET /api/v1/competitions/{competition_key}/teams` | Optional JWT | Trả quy mô đội Gold + danh sách đội; ẩn `contact_note`, `email`, `phone`, `pending_requests` với khách/người ngoài đội |
| `POST /api/v1/competitions/{competition_key}/teams` | Bearer JWT | Xác thực `competition_key` trên Gold, tạo đội + bản ghi đội trưởng `approved`, tự rút các đơn `pending` cũ trên cùng cuộc thi |
| `GET /api/v1/teams/my` | Bearer JWT | Liệt kê đội sinh viên đang tham gia (`approved`) hoặc đang chờ duyệt (`pending`) |
| `GET /api/v1/teams/{team_id}` | Optional JWT | Hồ sơ chi tiết đội kèm Mini-CV thành viên (sẵn sàng cho màn hình Team Summary ở `TASK-SRV-03`) |
| `PATCH /api/v1/teams/{team_id}` | Leader / Admin | Sửa thông tin đội, `max_members` (`>= approved_count`), đóng/mở tuyển (`closed` / `recruiting`) |
| `DELETE /api/v1/teams/{team_id}` | Leader / Admin | Giải tán đội (`ON DELETE CASCADE` toàn bộ `team_memberships`) |
| `POST /api/v1/teams/{team_id}/join` | Bearer JWT | Gửi yêu cầu gia nhập (hoặc mở lại đơn từng rút/bị từ chối); chặn nếu đội không `recruiting` hoặc đã thuộc đội khác (`409`) |
| `POST /api/v1/teams/{team_id}/leave` | Bearer JWT | Rút đơn `pending` hoặc rời đội (`approved` non-leader); tự mở lại `recruiting` nếu đội trước đó `full` |
| `PATCH /api/v1/teams/{team_id}/members/{membership_id}` | Leader / Admin | `approve` (khóa `FOR UPDATE`, tự rút `pending` ở đội khác, tự chuyển `full` khi đủ người), `reject`, hoặc `remove` |

---

## 3. Benchmarks & Quantitative Evidence

| Metric / Dimension | Baseline / Constraint | Measured Result | Verification Source |
| :--- | :--- | :--- | :--- |
| **Team OLTP & ACID Suite (`test_teams.py`)** | 100% pass, race-condition safe | `4 passed in 85.02s` (Supabase Cloud PG + R2 Gold, gồm `asyncio.gather` slot cuối `[200, 409]`) | [`tests/api/test_teams.py`](../../tests/api/test_teams.py) |
| **Full API, RTM & UI Hygiene Regression** | 100% pass across 6 test modules | `25 passed in 142.28s` (`test_teams`, `test_profile`, `test_auth_and_bookmarks`, `test_rag_and_openapi`, `test_rtm_qa02`, `test_frontend_ux_and_root_sync`) | `uv run pytest` (`POSTGRES_MODE=cloud`) |
| **RTM Bidirectional Traceability (`TASK-QA-02`)** | 100% BQ & 0 orphan columns | `293/293` cols (`OLTP=82`), `39/39` API endpoints, `0` orphans trong `675.52 ms` | [`src/acdp/v2/rtm_audit.py`](../../src/acdp/v2/rtm_audit.py) |
| **Ruff Static Lint** | 0 errors | `All checks passed!` | `uv run ruff check src/acdp/api src/acdp/v2/rtm_audit.py tests/api/test_teams.py` |
| **OpenAPI 3.1 -> TypeScript Codegen** | 0 errors | `230.2 ms` (`openapi.json` -> `apps/web/types/api.d.ts`) | `apps/web/package.json` (`gen:api`) |
| **Next.js 16 Typecheck & Production Build** | 0 TypeScript / Turbopack errors | `Compiled successfully in 1661ms`, `Finished TypeScript in 5.0s`, `6/6` static pages `387ms` | `apps/web` (`npm run typecheck`, `npm run build`) |

---

## 4. Key Decisions & Impact on ACDP

1. **Impact on Specs**: Cập nhật [`0004-serving-api-and-oltp-spec.md`](../specs/0004-serving-api-and-oltp-spec.md) lên 8 bảng OLTP (`competition_teams`, `team_memberships`) và 9 endpoints `/api/v1/competitions/*/teams` + `/api/v1/teams/*`.
2. **Impact on Traceability (`TASK-QA-02`)**: Bổ sung `US-27` và 27 cột OLTP vào [`rtm-registry.yaml`](../contracts/rtm-registry.yaml), chuyển `GET /api/v1/teams/{team_id}` trên `US-17` sang trạng thái đã triển khai.
3. **Impact on Downstream (`TASK-SRV-03`)**: Endpoint `GET /api/v1/teams/{team_id}` và `GET /api/v1/teams/my` đã sẵn sàng trả đủ thông tin đội + Mini-CV thành viên để màn hình `/teams/[teamId]` kết xuất bản tóm tắt gửi Giảng viên.

---

## 5. Manual Test, CLI Deployment & Advisor Demo Runbook

### Step 1: Chạy kiểm thử tĩnh & đồng bộ RTM (`ruff` + `rtm_audit`)

```powershell
uv run ruff check src/acdp/api src/acdp/v2/rtm_audit.py tests/api/test_teams.py tests/test_rtm_qa02.py tests/test_frontend_ux_and_root_sync.py
uv run python -m acdp.v2.rtm_audit --verify --out docs/experiments/data/qa02-rtm-audit-report.json
```

Captured Output:

```text
All checks passed!
========================================================================================
TASK-QA-02 REQUIREMENTS TRACEABILITY & ORPHAN FIELD AUDIT (rtm-registry.yaml)
Status: PASSED | Elapsed: 675.52 ms
----------------------------------------------------------------------------------------
User Stories Traced        : 27 (E2E: {'implemented_e2e': 22, 'partial_pending_cycle08': 5})
TASK-QA-03 BQ Coverage     : 24/24 (100.0%)
Kimball Bus Matrix         : 6 processes x 4 conformed dims
Columns Audited (100% Cov) : 293 (Silver=65, Gold=146, OLTP=82)
Unexplained Orphan Columns : 0
Disposition Breakdown      : {'ACTIVE_E2E': 210, 'PLANNED_CYCLE_08_09': 24, 'GOVERNANCE_RETAIN': 55, 'DEPRECATE_OR_FIX': 4}
Disposition by Layer       : {'silver': {'ACTIVE_E2E': 35, 'GOVERNANCE_RETAIN': 14, 'PLANNED_CYCLE_08_09': 13, 'DEPRECATE_OR_FIX': 3}, 'gold': {'ACTIVE_E2E': 110, 'GOVERNANCE_RETAIN': 25, 'PLANNED_CYCLE_08_09': 10, 'DEPRECATE_OR_FIX': 1}, 'oltp': {'ACTIVE_E2E': 65, 'GOVERNANCE_RETAIN': 16, 'PLANNED_CYCLE_08_09': 1, 'DEPRECATE_OR_FIX': 0}}
API & UI Coverage          : 39/39 FastAPI endpoints | 9/9 Next.js pages
Gold SQL Templates Dry-Run : 19 verified (0 errors=True)
========================================================================================
>> [QA-02 RTM REPORT SAVED] -> docs\experiments\data\qa02-rtm-audit-report.json
```

### Step 2: Chạy kiểm thử tích hợp Backend (Supabase Cloud OLTP + R2 Gold DuckDB)

```powershell
$env:POSTGRES_MODE='cloud'; uv run pytest tests/api/test_teams.py tests/api/test_profile.py tests/api/test_auth_and_bookmarks.py tests/api/test_rag_and_openapi.py tests/test_rtm_qa02.py tests/test_frontend_ux_and_root_sync.py -v
```

Captured Output:

```text
============================= test session starts =============================
platform win32 -- Python 3.11.14, pytest-9.2.0, pluggy-1.7.0 -- D:\Code\final-thesis\acdp-platform\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\Code\final-thesis\acdp-platform
configfile: pyproject.toml
plugins: anyio-4.16.0, langsmith-0.14.17
collecting ... collected 25 items

tests/api/test_teams.py::test_teams_gold_validation_and_solo_only_guard PASSED [  4%]
tests/api/test_teams.py::test_team_full_acid_lifecycle_privacy_and_mini_cv PASSED [  8%]
tests/api/test_teams.py::test_partial_unique_index_auto_withdraw_and_concurrent_approve PASSED [ 12%]
tests/api/test_teams.py::test_teams_rbac_and_my_teams_summary PASSED     [ 16%]
tests/api/test_profile.py::test_profile_requires_auth_and_defaults_for_new_student PASSED [ 20%]
tests/api/test_profile.py::test_profile_upsert_syncs_user_normalizes_skills_and_validates_urls PASSED [ 24%]
tests/api/test_profile.py::test_profile_pdf_upload_download_delete_and_privacy PASSED [ 28%]
tests/api/test_auth_and_bookmarks.py::test_auth_register_login_refresh_rotation_and_reuse_detection PASSED [ 32%]
tests/api/test_auth_and_bookmarks.py::test_bookmarks_idempotency_and_cross_user_isolation PASSED [ 36%]
tests/api/test_rag_and_openapi.py::test_openapi_31_contract_is_valid PASSED [ 40%]
tests/api/test_rag_and_openapi.py::test_rag_chat_persistence_ungrounded_and_outage PASSED [ 44%]
tests/api/test_rag_and_openapi.py::test_cloudflare_bge_m3_rag_pipeline_and_config PASSED [ 48%]
tests/api/test_rag_and_openapi.py::test_rag_llm_fallback_chain_and_ttl_cache PASSED [ 52%]
tests/api/test_rag_and_openapi.py::test_rag_litellm_router_fallback_mode PASSED [ 56%]
tests/test_rtm_qa02.py::test_rtm_audit_passes_100_pct_forward_and_zero_orphans PASSED [ 60%]
tests/test_rtm_qa02.py::test_kimball_bus_matrix_completeness PASSED      [ 64%]
tests/test_rtm_qa02.py::test_negative_unexplained_orphan_column_fails PASSED [ 68%]
tests/test_rtm_qa02.py::test_negative_invalid_api_or_ui_route_fails PASSED [ 72%]
tests/test_rtm_qa02.py::test_negative_missing_qa03_business_question_fails PASSED [ 76%]
tests/test_rtm_qa02.py::test_negative_broken_gold_sql_template_fails PASSED [ 80%]
tests/test_rtm_qa02.py::test_cli_verify_writes_json_report PASSED        [ 84%]
tests/test_frontend_ux_and_root_sync.py::test_public_frontend_has_no_internal_tech_or_method_jargon PASSED [ 88%]
tests/test_frontend_ux_and_root_sync.py::test_admin_frontend_security_and_swagger_route PASSED [ 92%]
tests/test_frontend_ux_and_root_sync.py::test_frontend_use_case_ux_enhancements PASSED [ 96%]
tests/test_frontend_ux_and_root_sync.py::test_root_openapi_env_compose_and_readme_are_synced PASSED [100%]

======================= 25 passed in 142.28s (0:02:22) =========================
```

### Step 3: Đồng bộ OpenAPI 3.1 & Build Frontend Next.js 16

```powershell
uv run python -m acdp.api.export_openapi --output openapi.json
Push-Location apps\web; npm run gen:api; npm run typecheck; npm run build; Pop-Location
```

Captured Output:

```text
Exported OpenAPI 3.1 schema -> openapi.json
> acdp-web@1.0.0 gen:api
> npx openapi-typescript ../../openapi.json -o types/api.d.ts
✨ openapi-typescript 7.13.0
🚀 ../../openapi.json → types/api.d.ts [230.2ms]

> acdp-web@1.0.0 typecheck
> tsc --noEmit

▲ Next.js 16.4.6 (Turbopack)
✓ Compiled successfully in 1661ms
✓ Generating static pages using 11 workers (6/6) in 387ms
├ ƒ /competitions/[key]
```

### Step 4: Kịch bản Demo trực tiếp trước Giảng viên (5–10 phút)

1. Mở `/competitions`, chọn một cuộc thi cho phép lập đội (ví dụ `Zalo AI Challenge 2026` với giới hạn `1–5` thành viên), bấm nút **Tìm & Lập đội thi** để cuộn xuống phân khu đội thi.
2. Đăng nhập tài khoản Sinh viên 1 $\rightarrow$ bấm **Tạo đội mới**, đặt sĩ số tối đa `2` thành viên, chọn vai trò `AI / ML Engineer`, nhập ghi chú liên hệ nội bộ rồi bấm **Xác nhận tạo đội**.
3. Mở cửa sổ ẩn danh xem trang cuộc thi ở chế độ khách/sinh viên ngoài đội $\rightarrow$ kiểm tra thông tin liên hệ nội bộ đã bị ẩn; đăng nhập Sinh viên 2 (đã điền `/profile`) $\rightarrow$ bấm **Xin tham gia đội** kèm vị trí ứng tuyển.
4. Quay lại Sinh viên 1 $\rightarrow$ mở mục **Yêu cầu chờ duyệt**, kiểm tra thẻ Mini-CV của Sinh viên 2 (MSSV, Ngành, % hồ sơ, Kỹ năng, liên kết CV) $\rightarrow$ bấm **Duyệt**. Quan sát đội đạt `2/2` thành viên, tự chuyển huy hiệu **Đã đủ người**, và Sinh viên 2 nhìn thấy thông tin liên hệ nội bộ.
5. Chuyển sang cuộc thi cá nhân (`Code Tour 2026`) để chứng minh hệ thống tự động nhận diện quy mô `1 người` từ Gold Layer và khóa chức năng lập đội.

---

## 6. Associated Artifacts & Code Links

| Artifact | Path | Role |
| :--- | :--- | :--- |
| **Visual Dossier (HTML)** | [`TASK-SRV-02-competition-team-formation-oltp-visual-dossier.html`](./TASK-SRV-02-competition-team-formation-oltp-visual-dossier.html) | Interactive 3-tier summary, Mermaid ERD/Sequence & Chart.js benchmarks |
| **OLTP Models** | [`models.py`](../../src/acdp/api/db/models.py) | `CompetitionTeam` (`competition_teams`) & `TeamMembership` (`team_memberships`) |
| **Gold Constraint Helper** | [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py) | `fetch_competition_team_constraints()` (TTL cached) |
| **Pydantic Schemas** | [`teams.py`](../../src/acdp/api/schemas/teams.py) | Request/Response DTOs with tag normalization & length bounds |
| **FastAPI Router** | [`teams.py`](../../src/acdp/api/routers/teams.py) | 9 pure-OLTP ACID endpoints (`/competitions/*/teams`, `/teams/*`) |
| **Frontend Component** | [`CompetitionTeamsSection.tsx`](../../apps/web/components/competitions/CompetitionTeamsSection.tsx) | Interactive team creation, join request, and leader review UI |
| **Competition Detail Page** | [`page.tsx`](../../apps/web/app/competitions/%5Bkey%5D/page.tsx) | Embeds `CompetitionTeamsSection` and hero anchor button |
| **Automated Test Suite** | [`test_teams.py`](../../tests/api/test_teams.py) | 4 integration tests covering Gold rules, ACID lifecycle, concurrency & RBAC |

---

## 7. Search Provenance & Verifiable References (`DIR-020`)

| # | Search Query (`search_web`) | Purpose | Verified Canonical URL / DOI | Link Check Status |
| :---: | :--- | :--- | :--- | :---: |
| 1 | `PostgreSQL 17 18 SELECT FOR UPDATE row level locking partial unique index ACID concurrency official documentation` | Xác thực cơ chế `FOR UPDATE` khóa hàng kết hợp Partial Unique Index trên PostgreSQL 17/18 | https://www.postgresql.org/docs/current/explicit-locking.html | `HEALTHY` |
| 2 | `PostgreSQL 17 18 SELECT FOR UPDATE row level locking partial unique index ACID concurrency official documentation` | Tham chiếu cú pháp và hành vi `CREATE UNIQUE INDEX ... WHERE` cho quy tắc 1 SV / 1 đội | https://www.postgresql.org/docs/current/indexes-partial.html | `HEALTHY` |
| 3 | `SQLAlchemy 2.0 asyncio with_for_update asyncpg transaction isolation best practices official docs` | Xác thực cấu hình `AsyncSession` (`expire_on_commit=False`) với `asyncpg` | https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html | `HEALTHY` |
| 4 | `SQLAlchemy 2.0 asyncio with_for_update asyncpg transaction isolation best practices official docs` | Tham chiếu API `Select.with_for_update()` trong SQLAlchemy 2.0 | https://docs.sqlalchemy.org/en/20/core/selectable.html | `HEALTHY` |
