# `TASK-QA-08`: Thiết lập CI/CD Pipeline & Automated Data Validation Gate

| Thuộc tính | Giá trị |
| :--- | :--- |
| Document ID | `TASK-QA-08` (Cycle 08, TLCN Phase 1) |
| Primary Owner | Đỗ Kiến Hưng (`@darktheDE`) & Nguyễn Văn Quang Duy (`@QuangDuyReal`) |
| Institution | Khoa Công nghệ Thông tin, Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE) |
| Date Updated | 2026-12-06 |
| Deliverable Type | GitHub Actions Zero-Secret CI/CD Pipeline, Offline Medallion Data Validation Gate & Visual Dossier |
| Status | Completed (4/4 Medallion Gates, 8/8 OWASP Gates, 149/149 Non-API Pytest & Next.js 16 Build PASS) |

---

## 1. Bối cảnh & Kiểm chứng 3 Trục (3-Axis Verification)

Trước `TASK-QA-08`, thư mục `.github/workflows/` mới chỉ tồn tại [`keep-alive.yml`](../../.github/workflows/keep-alive.yml) phục vụ tác vụ định kỳ (**Cron Ops**: đánh thức Hugging Face Spaces/Supabase/Qdrant Cloud và sao lưu `pg_dump` hàng tuần bằng bộ Cloud Secrets). Khoảng trống đó khiến các commit đẩy lên nhánh phát triển hoặc Pull Request vào `main` chưa có chốt chặn tự động đối với chất lượng dữ liệu Bronze/Silver/Gold (`DIR-022`), hợp đồng bảo mật (`TASK-SEC-03`), kiểm thử API và quá trình đóng gói giao diện Next.js 16.

| Trục kiểm chứng | Cơ sở & Hiện thực hóa trong `TASK-QA-08` |
| :--- | :--- |
| **Lý thuyết (Theory)** | Áp dụng mô hình **Continuous Data Testing / DataOps CI/CD** gồm 5 giai đoạn (*Lint, Optimize, Parse, Validate, Observe*) và bộ điều khiển kiểm soát truy vết (*Controls Scorecard*) theo Valiaiev (2025, `arXiv:2511.12277`), kết hợp nguyên tắc kiểm thử cô lập theo cấu hình sản xuất và lan truyền phụ thuộc theo dòng dữ liệu (*Lineage-Aware CI*) từ Yang et al. (*PVLDB*, 2025, DOI `10.14778/3750601.3750613`). |
| **Thực tiễn (Practice)** | Tách bạch tuyệt đối **Cron Ops** ([`keep-alive.yml`](../../.github/workflows/keep-alive.yml)) với **CI Validation Pipeline** ([`ci-validation.yml`](../../.github/workflows/ci-validation.yml)). Toàn bộ 3 job CI chạy song song hoàn toàn offline với **0 repository secrets** (`$0` trên GitHub Actions Free Tier) thông qua container `postgres:18.7-alpine3.23`, stub `InMemoryR2Client` và tùy chọn `ACDP_GOLD_LOCAL_DIR`. |
| **Người dùng & Nhóm phát triển (Users & Team)** | Loại bỏ sớm lỗi cú pháp, vi phạm bảo mật OWASP, dữ liệu sai phạm vi `2025–2027` hoặc thiếu website chính thức (`DIR-022`), lỗi toàn vẹn Star Schema và lỗi biên dịch TypeScript/Next.js trước khi hợp nhất vào nhánh `main` và môi trường Demo. |

---

## 2. Kiến trúc CI/CD Tách Biệt & Luồng 3 Job Song Song

```mermaid
flowchart TB
    subgraph OPS["Cron Ops (.github/workflows/keep-alive.yml) - Dùng Cloud Secrets"]
        K1["Schedule 02:15 UTC Daily: Keep-Alive + Live R2/Qdrant/Supabase Audit"]
        K2["Schedule 02:30 UTC Sunday: Weekly pg_dump -> R2 backups/oltp/"]
    end

    subgraph CI["CI Validation (.github/workflows/ci-validation.yml) - 0 Secrets ($0)"]
        TRIG["Trigger: push (main only) | workflow_dispatch (refs/heads/main)"]
        TRIG --> J1["Job 1: python-lint-api-security<br/>+ service postgres:18.7-alpine3.23<br/>ruff · security_audit · seed Gold · pytest · doc-drift"]
        TRIG --> J2["Job 2: data-validation-gate<br/>Bronze DQ-01 · Silver ODCS DQ-03<br/>Gold 50/50 DQ-05 · 2-Pass SHA-256 DQ-06"]
        TRIG --> J3["Job 3: frontend-typecheck-build<br/>Node 24 · npm ci (apps/web)<br/>tsc --noEmit · next build (Turbopack)"]
    end
```

### 2.1 Đặc tả 3 Job Song Song trong [`ci-validation.yml`](../../.github/workflows/ci-validation.yml)

| Job ID | Môi trường & Dịch vụ | Các bước kiểm định thực thi | Chốt chặn & Artifact |
| :--- | :--- | :--- | :--- |
| **`python-lint-api-security`** | `ubuntu-latest` (`15m`), `uv` + Python `3.11`, Service `postgres:18.7-alpine3.23` | `ruff check src tests`, `acdp.v2.security_audit` (`G1–G8`), `ci_data_gate --seed-ci-gold-dir /tmp/acdp-ci-gold`, `pytest --junitxml=/tmp/pytest-results.xml -q`, `audit_doc_drift.py --strict` | Xuất bảng kết quả bảo mật + Pytest vào `$GITHUB_STEP_SUMMARY` |
| **`data-validation-gate`** | `ubuntu-latest` (`10m`), `uv` + Python `3.11` (`--frozen --all-extras`) | `python -m acdp.v2.ci_data_gate --run-all --json-out /tmp/ci-data-gate-report.json --summary-file "$GITHUB_STEP_SUMMARY"` | Tải lên artifact JSON lưu `14` ngày + bảng 4 tầng vào `$GITHUB_STEP_SUMMARY` |
| **`frontend-typecheck-build`** | `ubuntu-latest` (`10m`), Node `24` (`npm ci` cache `apps/web/package-lock.json`) | `npm ci`, `npm run typecheck` (`tsc --noEmit`), `npm run build` (`NEXT_TELEMETRY_DISABLED=1`) | Xác nhận 12 route App Router + bảng kết quả vào `$GITHUB_STEP_SUMMARY` |

### 2.2 Cơ chế Opt-in Offline Gold Fixture (`ACDP_GOLD_LOCAL_DIR`)

Để toàn bộ 27 kiểm thử tích hợp API trong [`tests/api/`](../../tests/api) chạy thật mà không phụ thuộc secrets Cloudflare R2, [`duckdb_client.py`](../../src/acdp/api/db/duckdb_client.py) bổ sung hàm `_get_local_gold_dir()` đọc biến môi trường `ACDP_GOLD_LOCAL_DIR`:

| Chế độ vận hành | Điều kiện kích hoạt | Nguồn nạp 15 bảng Gold Parquet | Bảo toàn `DIR-021` |
| :--- | :--- | :--- | :--- |
| **Production / Docker mặc định** | `ACDP_GOLD_LOCAL_DIR` trống hoặc không đặt | `s3://<bucket>/gold/*.parquet` qua DuckDB `httpfs` | Giữ nguyên 100% hành vi Cloud R2 |
| **CI Offline / Pytest cục bộ** | `ACDP_GOLD_LOCAL_DIR=/tmp/acdp-ci-gold` | Nạp 15 tệp `.parquet` tạo bởi `seed_ci_gold_fixture(count=20)` | Cách ly hoàn toàn, không ghi ra repo |

---

## 3. Cổng Kiểm định Dữ liệu 4 Tầng Offline (`src/acdp/v2/ci_data_gate.py`)

Module [`ci_data_gate.py`](../../src/acdp/v2/ci_data_gate.py) thống nhất 4 chốt chặn từ `TASK-DQ-01`, `TASK-DQ-03`, `TASK-DQ-05` và `TASK-DQ-06` thành một lệnh CLI duy nhất (`0` gói thư viện mới):

| Stage ID | Tầng | Fixture & Cơ chế giả lập | Tiêu chí PASS bắt buộc |
| :--- | :--- | :--- | :--- |
| **`bronze_dq01`** | Bronze | `InMemoryR2Client` + 3 HTML đa trang `ACDP_PAGE_BOUNDARY` + Silver/Gold Parquet trong RAM | 100% Taxonomy/UTF-8/Boundary/Provenance/SHA-256, 2-pass skip `delta=0`, chặn ghi đè `IfNoneMatch="*"` (`HTTP 412`), và bẫy `TamperTrap` phát hiện sửa 1 byte |
| **`silver_odcs_dq03`** | Silver | `docs/contracts/acdp-silver-competition.odcs.yaml` + `valid_silver_batch.json` + `invalid_silver_batch.json` | Đồng bộ `ODCS v3.2.0` (`19` rules), batch hợp lệ `0` lỗi CRITICAL, batch bẩn kích hoạt Circuit Breaker (`>= 10` lỗi CRITICAL theo `DIR-022`) |
| **`gold_integrity_dq05`** | Gold | `tests/fixtures/dq04/multi_source_and_season_batch.json` (16 -> 12 thực thể) | `50/50` Core Grain/SK/RI/Reconciliation (`0.0 VND` bridge drift), `19/19` câu hỏi nghiệp vụ RTM Gold SQL, `4/4` legacy BI views |
| **`gold_determinism_dq06`** | End-to-End | 2 lượt `export_silver_parquet` + `build_gold_star_schema` độc lập, hàm băm `compute_gold_canonical_snapshot()` | `15/15` bảng Gold Parquet khớp SHA-256 tuyệt đối (`04e287aa873523cb...`) |

---

## 4. Kết quả Benchmark & Đo lường Thực nghiệm (Quantitative Benchmarks)

Toàn bộ số liệu dưới đây được đo trực tiếp trên môi trường máy phát triển ngày **2026-12-06** sau chỉnh sửa mã nguồn cuối cùng (tệp JSON gốc lưu tại [`qa08-ci-data-gate-report.json`](../experiments/data/qa08-ci-data-gate-report.json) và [`qa08-benchmark-results.json`](../experiments/data/qa08-benchmark-results.json)).

### 4.1 Hiệu năng 4 Tầng Data Validation Gate (3 lượt đo liên tiếp)

| Stage ID | Lượt 1 / Cold (ms) | Lượt 2 (ms) | Lượt 3 (ms) | Trung bình 3 lượt (ms) | Kết quả |
| :--- | ---: | ---: | ---: | ---: | :---: |
| **`bronze_dq01`** | `666.03` | `4.13` | `5.03` | `225.06` | `PASS` |
| **`silver_odcs_dq03`** | `271.62` | `255.00` | `274.93` | `267.18` | `PASS` |
| **`gold_integrity_dq05`** | `997.54` | `1085.05` | `1118.02` | `1066.87` | `PASS` |
| **`gold_determinism_dq06`** | `1048.93` | `1182.09` | `1233.93` | `1154.98` | `PASS` |
| **Tổng cộng (`--run-all`)** | **`2984.44`** | **`2526.62`** | **`2632.25`** | **`2714.44`** | **`4/4 PASS`** |

### 4.2 Tổng hợp các Cổng Kiểm định Toàn Pipeline CI

| Cổng Kiểm định | Phạm vi thực thi | Kết quả thực đo | Thời gian | Yêu cầu Secret |
| :--- | :--- | :--- | :---: | :---: |
| `uv run ruff check src tests` | Toàn bộ `src/` và `tests/` | `All checks passed!` (`0` lỗi) | `< 1s` | `0` |
| `uv run python -m acdp.v2.security_audit` | 8 cổng bảo mật OWASP `G1–G8` | `8/8 gates PASS` (`108` files) | `1046.76 ms` | `0` |
| `uv run pytest tests/test_ci_validation_qa08.py -v` | Bộ kiểm thử chuyên biệt `TASK-QA-08` | `5/5 passed` | `11.58 s` | `0` |
| `uv run pytest --ignore=tests/api -q` | Toàn bộ Unit, DQ, Pipeline, Security, Sync | `149 passed` | `93.28 s` | `0` |
| `uv run pytest tests/api/test_rag_and_openapi.py -k "not persistence" -v` | OpenAPI 3.1 & RAG Fallback (không cần DB) | `4 passed, 1 deselected` | `2.25 s` | `0` |
| `uv run pytest tests/api/test_security_owasp.py -k "max_output_tokens or fail_fast" -v` | JWT Fail-Fast & Token Cap (không cần DB) | `2 passed, 6 deselected` | `0.99 s` | `0` |
| `cd apps/web; npm run typecheck; npm run build` | TypeScript + Next.js `16.4.6` Turbopack | `12` routes compiled sạch | `19 s` | `0` |

> **Lưu ý phạm vi chạy cục bộ đối với 21 test còn lại trong `tests/api/`**: Trên GitHub Actions, Job 1 tự động bật container `postgres:18.7-alpine3.23` nên chạy trọn vẹn toàn bộ `tests/api/` (27/27 tests). Tại môi trường Windows không bật Docker PostgreSQL, 21 test kết nối `asyncpg` tới OLTP được xác minh tách biệt với 6 unit test offline phía trên.

---

## 5. Manual Test, CLI Deployment & Advisor Demo Runbook

Phần hướng dẫn chạy kiểm thử trực tiếp trên terminal (PowerShell) phục vụ đánh giá trước Giảng viên Hướng dẫn (`5–10 phút`).

### Bước 1: Chạy Ruff Lint và Pre-Deployment Security Gate (`G1–G8`)

```powershell
uv run ruff check src tests
uv run python -m acdp.v2.security_audit
```

Captured Output:

```text
All checks passed!
========================================================================================
TASK-SEC-03 PRE-DEPLOYMENT SECURITY GATE AUDIT | Mode: preflight
Status: PASSED (8/8 gates) | Files Scanned: 108 | Elapsed: 1046.76 ms
----------------------------------------------------------------------------------------
[PASS] G1 | Secret Isolation & NEXT_PUBLIC_ Boundary (OWASP A02/A04:2025) | 4/4 checks | 937.15 ms
[PASS] G2 | Fail-Fast JWT & Cookie Hardening (OWASP A04:2025) | 3/3 checks | 9.91 ms
[PASS] G3 | Auth-Only RAG Gate (OWASP A01:2025) | 3/3 checks | 62.30 ms
[PASS] G4 | Multi-Tier Rate Limiting & Token Cap (OWASP A06/A07 & LLM10:2025) | 3/3 checks | 5.43 ms
[PASS] G5 | Hidden Public Docs & Protected Admin Docs (OWASP A02:2025) | 2/2 checks | 14.62 ms
[PASS] G6 | Admin RBAC & Kill-Switch (OWASP A01:2025) | 4/4 checks | 10.32 ms
[PASS] G7 | Strict CORS, Security Headers & 500 Masking (OWASP A02/A10:2025) | 3/3 checks | 6.25 ms
[PASS] G8 | Free-Tier $0 Hard-Cap Guardrail (OWASP LLM10:2025 ($0 Cap)) | 3/3 checks | 0.30 ms
========================================================================================
```

### Bước 2: Thực thi Cổng Kiểm định Dữ liệu 4 Tầng Offline (`Job 2`)

```powershell
uv run python -m acdp.v2.ci_data_gate --run-all --json-out docs/experiments/data/qa08-ci-data-gate-report.json
```

Captured Output:

```text
==============================================================================================
TASK-QA-08 OFFLINE MEDALLION DATA VALIDATION GATE | Status: PASSED (4/4 stages) | Elapsed: 2898.58 ms
----------------------------------------------------------------------------------------------
Stage ID                 Layer        Status    Time(ms)  Summary
----------------------------------------------------------------------------------------------
bronze_dq01              Bronze       PASS        563.47  3/3 v2 HTML | 100% Provenance & SHA-256 | 2-Pass Skip=True | 412 Guard=True | TamperTrap=True
silver_odcs_dq03         Silver       PASS        268.61  ODCS v3.2.0 (19 rules) | Valid Batch: 0 critical fails | Invalid Batch: 10 critical fails tripped
gold_integrity_dq05      Gold         PASS       1017.39  Core 50/50 | RTM Gold BQ 19/19 | Legacy Views 4/4 | Drift=0.0 VND
gold_determinism_dq06    End-to-End   PASS       1048.76  15/15 Gold Parquet tables SHA-256 identical | digest=04e287aa873523cb...
==============================================================================================
>> [QA-08 REPORT SAVED] -> docs\experiments\data\qa08-ci-data-gate-report.json
```

### Bước 3: Chạy Bộ Pytest Chuyên biệt `TASK-QA-08` và Kiểm tra Build Frontend (`Job 3`)

```powershell
uv run pytest tests/test_ci_validation_qa08.py -v
cd apps/web; npm run typecheck; npm run build
```

Captured Output:

```text
tests/test_ci_validation_qa08.py::test_ci_workflow_yaml_contract_and_zero_secrets PASSED [ 20%]
tests/test_ci_validation_qa08.py::test_ci_data_gate_all_four_medallion_stages_pass_offline PASSED [ 40%]
tests/test_ci_validation_qa08.py::test_ci_data_gate_negative_guards_fail_fast PASSED [ 60%]
tests/test_ci_validation_qa08.py::test_seed_ci_gold_fixture_and_duckdb_local_override PASSED [ 80%]
tests/test_ci_validation_qa08.py::test_ci_data_gate_cli_exit_codes_and_summary_file PASSED [100%]
============================= 5 passed in 11.58s ==============================

> acdp-web@1.0.0 typecheck
> tsc --noEmit

> acdp-web@1.0.0 build
> next build

▲ Next.js 16.4.6 (Turbopack)
✓ Compiled successfully in 1837ms
  Finished TypeScript in 3.8s ...
✓ Generating static pages using 11 workers (7/7) in 749ms
```

### Bước 4: Kịch bản Trình bày trước Giảng viên Hướng dẫn (5–10 phút)

1. **Phút 0–2 (Tổng quan kiến trúc)**: Mở [`TASK-QA-08-ci-pipeline-and-dq-tests-visual-dossier.html`](./TASK-QA-08-ci-pipeline-and-dq-tests-visual-dossier.html) trên trình duyệt để trình bày 4 thẻ KPI và sơ đồ tách biệt `keep-alive.yml` (Cron Ops) vs `ci-validation.yml` (3 job CI song song `0` secrets).
2. **Phút 2–5 (Thực thi Live CLI)**: Chạy Bước 1 và Bước 2 trên PowerShell để chứng minh 4 chốt Bronze/Silver/Gold/Determinism hoàn tất dưới 3 giây mà không cần kết nối mạng hay khóa trả phí.
3. **Phút 5–10 (Kiểm chứng Fail-Fast & Đóng gói)**: Mở [`tests/test_ci_validation_qa08.py`](../../tests/test_ci_validation_qa08.py) chỉ rõ hàm kiểm tra `0 secrets.` trong YAML, cơ chế phát hiện sửa đổi 1 byte SHA-256 ở Bronze và Circuit Breaker ở Silver, sau đó chạy `check_delivery_package.py --task-id TASK-QA-08`.

---

## 6. Search Provenance & Verifiable References (`DIR-020`)

| Nguồn / Tài liệu | Truy vấn tìm kiếm (`search_web`) | URL / DOI xác thực trực tiếp |
| :--- | :--- | :--- |
| **Valiaiev (Nov 2025) — DataOps CI/CD** | `"DataOps-driven CI/CD for analytics repositories" arxiv` | [arXiv:2511.12277](https://arxiv.org/abs/2511.12277) |
| **Yang et al. (PVLDB 2025) — Warehouse CI/CD** | `"Unlocking the Power of CI/CD for Data Pipelines in Distributed Data Warehouses" "vldb.org" OR "doi.org"` | [DOI 10.14778/3750601.3750613](https://doi.org/10.14778/3750601.3750613) |
| **GitHub `actions/checkout` Releases** | `site:github.com/actions/checkout/releases` | [actions/checkout releases](https://github.com/actions/checkout/releases) |
| **GitHub `actions/setup-node` Releases** | `site:github.com/actions/setup-node/releases` | [actions/setup-node releases](https://github.com/actions/setup-node/releases) |
| **Astral `setup-uv` & `uv` Docs** | `"astral-sh/setup-uv" latest release version 2026 github actions` | [astral-sh/setup-uv releases](https://github.com/astral-sh/setup-uv/releases) · [Astral uv Docs](https://docs.astral.sh/uv/) |
