# TASK-OPS-05: Nâng cấp Prefect 3 Flow sang Pipeline v2 & Đồng bộ FINAL-REPORT.MD

| Thuộc tính | Giá trị |
| :--- | :--- |
| **Task ID** | `TASK-OPS-05` |
| **Related Sprint** | Cycle 08 / TLCN Final Closure |
| **Primary Owner** | Do Kien Hung & Nguyen Van Quang Duy |
| **Date Completed** | `2026-12-06` |
| **Deliverable Type** | Engineering & Architecture Synchronization |
| **Status** | Integrated into Codebase (`8/8` Pytest, `ruff` 0 errors) |

---

## 1. Executive Summary & Objective

Trước `TASK-OPS-05`, tệp điều phối [`src/acdp/flows/medallion_pipeline.py`](../../src/acdp/flows/medallion_pipeline.py) vẫn gọi các mô-đun `v1` cũ (`2_instruction`, `4_analytics_gold`, `3_ingest_to_qdrant`), chưa tích hợp tầng phát hiện URL 3 lớp, chưa kích hoạt cổng hợp đồng ODCS/DQ-05, chưa phát hành chứng từ `PipelineRunManifest`, và chưa có chế độ chạy thử ngoại tuyến (`--dry-run`). Độ lệch này được ghi nhận là **lỗi sai lệch P0 #7** khi đối chiếu với mô tả kiến trúc Prefect 3 `v2` tại Chương 2–3 của [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD).

Để bảo toàn toàn bộ kịch bản `v1` cũ phục vụ đối chiếu lịch sử theo `DIR-022`, `TASK-OPS-05` giữ nguyên `src/acdp/flows/medallion_pipeline.py` và triển khai gói điều phối mới tại [`src/acdp/v2/flow/medallion_pipeline.py`](../../src/acdp/v2/flow/medallion_pipeline.py) cùng [`src/acdp/v2/flow/__init__.py`](../../src/acdp/v2/flow/__init__.py). Luồng mới kết nối trực tiếp 5 tác vụ Prefect 3 trên `src/acdp/v2/`, thực thi cơ chế ngắt mạch fail-fast khi hợp đồng ODCS hoặc DQ-05 thất bại, phát hành `PipelineRunManifest` lên `manifests/` trên Cloudflare R2, và đồng bộ Bảng 3.3 cùng Mục 3.8.1 trong `FINAL-REPORT.MD`.

---

## 2. Research Findings & Technical Architecture

### 2.1 Kiến trúc DAG 5 Tác vụ Prefect 3 trên Nhánh `v2/`

```mermaid
flowchart LR
    T1["Task 1: Discovery & Bronze<br/>retries=2, delay=5s<br/>discovery.py · bronze_crawl.py · bronze_validate.py"]
    T2["Task 2: Silver Hybrid & ODCS<br/>retries=1, delay=5s<br/>silver_transform.py · entity_resolution.py · data_contracts.py"]
    T3["Task 3: Gold Star & DQ-05<br/>retries=1, delay=5s<br/>gold_star_schema.py · gold_validate.py"]
    T4["Task 4: Qdrant RAG Ingest<br/>retries=1, delay=5s<br/>rag_ingest.py (UUIDv5 · Dual-Layer)"]
    T5["Task 5: Emit Run Manifest<br/>retries=1, delay=2s<br/>run_manifest.py -> R2 manifests/"]

    T1 -->|"v2 HTML / InMemoryBronzeStore<br/>(Chặn nếu 0 HTML)"| T2
    T2 -->|"Silver Parquets + ODCS Gate<br/>(Fail-fast DataContractViolationError)"| T3
    T3 -->|"15 Gold Parquets + DQ-05 Gate<br/>(50/50 Core + 19/19 BQ)"| T4
    T4 -->|"COMPLETE / SKIPPED"| T5
    T1 -.->|"StageExecutionRecord"| T5
    T2 -.->|"StageExecutionRecord"| T5
    T3 -.->|"StageExecutionRecord"| T5
```

### 2.2 Đối sánh Luồng `v1` Cũ (`src/acdp/flows/`) và Luồng `v2` Mới (`src/acdp/v2/flow/`)

| Tiêu chí | Luồng `v1` (`src/acdp/flows/medallion_pipeline.py`) | Luồng `v2` (`src/acdp/v2/flow/medallion_pipeline.py`) |
| :--- | :--- | :--- |
| **Mô-đun phụ thuộc** | Import động `2_instruction`, `4_analytics_gold`, `3_ingest_to_qdrant` | Import trực tiếp `src/acdp/v2/` (`discovery`, `bronze_crawl`, `bronze_validate`, `silver_transform`, `data_contracts`, `gold_star_schema`, `gold_validate`, `rag_ingest`, `run_manifest`), `0` phụ thuộc `v1` |
| **Cấu trúc DAG** | 4 `@task` cơ bản, bỏ qua Discovery và Run Manifest | **5 `@task` Prefect 3** + `@flow` `medallion_lakehouse_flow`, ghi đủ 6 `StageExecutionRecord` |
| **Kiểm soát chất lượng (WAP)** | Chỉ kiểm đếm tệp > 0 trên R2 | Fail-fast tại Bronze (`v2_html_count == 0`), Silver ODCS (`DataContractViolationError`), và Gold `TASK-DQ-05` (`50/50` Core + `19/19` BQ) |
| **Chứng từ & Truy vết gốc** | Không có Run Manifest | Phát hành `PipelineRunManifest` lên `s3://<bucket>/manifests/year=YYYY/month=MM/day=DD/{run_id}.json` và `manifests/latest_run_manifest.json` |
| **Chế độ kiểm thử ngoại tuyến** | Không có (`100%` phụ thuộc R2) | Hỗ trợ `--dry-run` (trên fixture `DQ-04` + `InMemoryBronzeStore` + `QdrantClient(":memory:")`), kèm `--direct` (`< 1.7 s`) và `--ephemeral` (tự bật server tạm khi `:4200` tắt) |
| **Cảnh báo nạp gói (`runpy`)** | Import trực tiếp | Dùng lazy `__getattr__` (PEP 562) trong `src/acdp/v2/flow/__init__.py` để chạy `python -m` không sinh `RuntimeWarning` |

### 2.3 Giải quyết Profile Cục bộ trên Windows (`PREFECT_API_URL`)

Trên máy trạm Windows, cấu hình mặc định `PREFECT_API_URL=http://127.0.0.1:4200/api` gây `RuntimeError: Failed to reach API` nếu người vận hành chưa khởi chạy container `prefect-server`. Hàm `main()` của `src/acdp/v2/flow/medallion_pipeline.py` kiểm tra nhanh `/health` (timeout `1.0 s`) và tự động chuyển sang `temporary_settings({PREFECT_API_URL: None, PREFECT_SERVER_ALLOW_EPHEMERAL_MODE: True})` khi cổng `:4200` không khả dụng, đồng thời cung cấp cờ `--direct` (gọi `.fn(..., direct=True)`) cho kịch bản CI hoặc smoke-test tức thì.

---

## 3. Benchmarks & Quantitative Evidence

### 3.1 Đo lường Hiệu năng Từng Giai đoạn trên Fixture `DQ-04` (`16 -> 12` Cuộc thi)

| Giai đoạn / Chỉ số đo | Điều kiện / Cấu hình | Giá trị thực đo | Nguồn kiểm chứng |
| :--- | :--- | :---: | :--- |
| `Stage 1: discovery` | Offline `--dry-run --direct` (`16` URLs) | **`0.132 ms`** | `PipelineRunManifest.stages[0]` |
| `Stage 2: bronze` | `InMemoryBronzeStore` (`16` HTML objects) | **`0.537 ms`** | `PipelineRunManifest.stages[1]` |
| `Stage 3: silver` | Clean MD + 5-step ER + ODCS + `3` Parquets | **`634.500 ms`** | `PipelineRunManifest.stages[2]` |
| `Stage 4: gold` | Two-Tier Gold Star Schema (`15` Parquets) | **`365.876 ms`** | `PipelineRunManifest.stages[3]` |
| `Stage 5: gold_validate` | `TASK-DQ-05` (`50/50` Core + `19/19` BQ SQL) | **`597.223 ms`** | `PipelineRunManifest.stages[4]` |
| `Stage 6: qdrant` | `QdrantClient(":memory:")` (`12` points, 64d) | **`36.457 ms`** | `PipelineRunManifest.stages[5]` |
| Tổng thời gian `--direct` | CLI `medallion_pipeline --dry-run --direct --ingest-qdrant` | **`1,567.40 ms`** (`1.69 s` wall-clock) | Output CLI mục 5.2 |
| Tổng thời gian `--ephemeral` | Prefect 3 Temporary Server (`127.0.0.1:8189`) | **`1,956.43 ms`** in-flow (`26.84 s` wall-clock) | Output CLI mục 5.3 |
| Kích thước `PipelineRunManifest` | JSON định dạng `indent=2` (đủ `12` lineage records) | **`45,414 B`** (`46,423 B` có `--manifest-out`) | Output CLI & kiểm thử `--manifest-out` |
| Idempotency 2 lượt liên tiếp | Run 1 vs Run 2 (`dry_run=True`, `ingest_qdrant=True`) | **`100%`** (`Gold=6facbac1...`, `Qdrant=a387d913...`) | `test_dry_run_two_consecutive_runs_are_idempotent` |
| Kiểm thử tĩnh & đơn vị | `ruff check` + `pytest tests/test_medallion_pipeline_v2.py` | **`0` lỗi lint · `8/8 PASSED`** (`29.34 s`) | Output `ruff` & `pytest` mục 5.1 |

---

## 4. Key Decisions & Impact on ACDP

1. **Giữ nguyên bản `v1` theo yêu cầu giữ di sản đối chiếu (`DIR-022`)**: Tệp [`src/acdp/flows/medallion_pipeline.py`](../../src/acdp/flows/medallion_pipeline.py) không bị sửa đổi; toàn bộ kiến trúc Prefect 3 mới nằm gọn trong gói `src/acdp/v2/flow/`.
2. **Đóng dứt điểm lỗi sai lệch P0 #7 trên `FINAL-REPORT.MD`**: Bảng 3.3 (dòng 785) và Mục 3.8.1 (dòng 1315–1325) của [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) đã được cập nhật khớp 100% tên 5 `@task` (`task_discovery_and_bronze`, `task_silver_hybrid_and_odcs`, `task_build_gold_and_validate`, `task_ingest_qdrant_v2`, `task_emit_run_manifest`), chính sách retry, chế độ `--dry-run`, và đường dẫn `src/acdp/v2/flow/medallion_pipeline.py`.
3. **Nền tảng trực tiếp cho `TASK-QA-08` và `TASK-CLD-08`**: Chế độ `--dry-run --direct` chạy dưới `2 giây` không cần mạng/R2/LLM, cho phép tích hợp thẳng vào pipeline CI/CD GitHub Actions (`ci-validation.yml`) và vận hành live trên Cloud.

---

## 5. Manual Test, CLI Deployment & Advisor Demo Runbook

### 5.1 Kiểm thử Tĩnh (`ruff`) & Bộ Kiểm thử Tự động (`pytest`)

```powershell
uv run ruff check src/acdp/v2/flow/ tests/test_medallion_pipeline_v2.py
uv run pytest tests/test_medallion_pipeline_v2.py -v
```

Captured Output:

```text
All checks passed!
============================= test session starts =============================
platform win32 -- Python 3.11.14, pytest-9.2.0, pluggy-1.7.0 -- D:\Code\final-thesis\acdp-platform\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\Code\final-thesis\acdp-platform
configfile: pyproject.toml
plugins: anyio-4.16.0, langsmith-0.14.17
collecting ... collected 8 items

tests/test_medallion_pipeline_v2.py::test_v2_flow_has_zero_v1_imports_and_five_prefect_tasks PASSED [ 12%]
tests/test_medallion_pipeline_v2.py::test_dry_run_e2e_with_qdrant_and_reverse_lineage PASSED [ 25%]
tests/test_medallion_pipeline_v2.py::test_dry_run_without_qdrant_marks_stage_skipped PASSED [ 37%]
tests/test_medallion_pipeline_v2.py::test_dry_run_two_consecutive_runs_are_idempotent PASSED [ 50%]
tests/test_medallion_pipeline_v2.py::test_odcs_fail_fast_blocks_gold_and_qdrant PASSED [ 62%]
tests/test_medallion_pipeline_v2.py::test_live_r2_mode_orchestrates_v2_modules_and_uploads_manifest PASSED [ 75%]
tests/test_medallion_pipeline_v2.py::test_prefect_ephemeral_engine_runs_flow_and_retries_transient_failure PASSED [ 87%]
tests/test_medallion_pipeline_v2.py::test_cli_dry_run_direct_writes_valid_manifest_file PASSED [100%]

============================= 8 passed in 29.34s ==============================
```

### 5.2 Chạy Nhanh Toàn Luồng v2 Ngoại tuyến cho CI / Smoke Test (`--dry-run --direct`)

```powershell
uv run python -m acdp.v2.flow.medallion_pipeline --dry-run --direct --ingest-qdrant
```

Captured Output:

```text
Starting ACDP Medallion Lakehouse Flow v2 (run_id=acdp-v2-20261206T061737Z-4380a6a9, mode=offline_dry_run)...
>> [TASK 1: DRY-RUN] Discovery=16 URLs | Bronze HTML=16 objects.
>> [SILVER PARQUET ZSTD] 12 rows -> C:\Users\VIP\AppData\Local\Temp\acdp_prefect_v2_enyau0f0\silver\competitions.parquet
>> [SILVER PARQUET ZSTD] 1 rows -> C:\Users\VIP\AppData\Local\Temp\acdp_prefect_v2_enyau0f0\silver\prizes.parquet
>> [SILVER PARQUET ZSTD] 1 rows -> C:\Users\VIP\AppData\Local\Temp\acdp_prefect_v2_enyau0f0\silver\timeline_stages.parquet
>> [TASK 2: DRY-RUN] Silver resolved 16 -> 12 entities (ODCS gate passed, 3 Parquets).
>> [GOLD PARQUET EXPORTED] 15 tables/marts -> C:\Users\VIP\AppData\Local\Temp\acdp_prefect_v2_enyau0f0\gold
>> [STAR SCHEMA COMMITTED] In-memory build synced (15 Parquet objects).
>> [TASK 3: DRY_RUN] Gold 15 Parquets built | DQ-05=50/50 (BQs=19/19).
>> [TASK 4: DRY-RUN] Qdrant in-memory indexed 12 points across 12 domains.
ACDP Medallion Lakehouse Flow v2 completed successfully!

================ PREFECT v2 EXECUTION SUMMARY ================
Execution Mode  : direct_fn (offline_dry_run)
Run ID / Status : acdp-v2-20261206T061737Z-4380a6a9 -> COMPLETE
Bronze / Silver : 16 bronze -> 12 silver competitions
Gold / DQ-05    : 15 Parquets | DQ-05 Passed=True | sha256=6facbac1db073d0b...
Qdrant VectorDB : collection=acdp_prefect_v2_dry_run | points=12 | sha256=a387d913eff1abc5...
Manifest Bytes  : 45,414 B | Total Duration: 1567.40 ms
==============================================================
```

### 5.3 Demo Thực tế Qua Prefect 3 Ephemeral Engine trước Giảng viên (`--dry-run --ephemeral`)

```powershell
uv run python -m acdp.v2.flow.medallion_pipeline --dry-run --ephemeral --ingest-qdrant
```

Captured Output:

```text
13:16:57.313 | INFO    | prefect - Starting temporary server on http://127.0.0.1:8189
See https://www.prefect.io/docs/v3/concepts/server#how-to-guides for more information on running a dedicated Prefect server.
13:17:08.023 | INFO    | Flow run 'tungsten-whale' - Beginning flow run 'tungsten-whale' for flow 'ACDP Medallion Lakehouse Flow v2'
13:17:08.032 | INFO    | Flow run 'tungsten-whale' - Starting ACDP Medallion Lakehouse Flow v2 (run_id=acdp-v2-20261206T061708Z-dfe60232, mode=offline_dry_run)...
13:17:08.078 | INFO    | Task run '1. Discovery & Bronze-1fb' - >> [TASK 1: DRY-RUN] Discovery=16 URLs | Bronze HTML=16 objects.
13:17:08.085 | INFO    | Task run '1. Discovery & Bronze-1fb' - Finished in state Completed()
13:17:08.826 | INFO    | Task run '2. Silver Hybrid & ODCS-ac4' - Finished in state Completed()
13:17:09.869 | INFO    | Task run '3. Gold Star & DQ-05-62a' - Finished in state Completed()
13:17:09.937 | INFO    | Task run '4. Qdrant RAG Ingest-e86' - Finished in state Completed()
13:17:10.025 | INFO    | Task run '5. Emit Run Manifest-d6e' - Finished in state Completed()
13:17:10.060 | INFO    | Flow run 'tungsten-whale' - Finished in state Completed()
13:17:10.081 | INFO    | prefect - Stopping temporary server on http://127.0.0.1:8189

================ PREFECT v2 EXECUTION SUMMARY ================
Execution Mode  : prefect_ephemeral (offline_dry_run)
Run ID / Status : acdp-v2-20261206T061708Z-dfe60232 -> COMPLETE
Bronze / Silver : 16 bronze -> 12 silver competitions
Gold / DQ-05    : 15 Parquets | DQ-05 Passed=True | sha256=6facbac1db073d0b...
Qdrant VectorDB : collection=acdp_prefect_v2_dry_run | points=12 | sha256=a387d913eff1abc5...
Manifest Bytes  : 45,412 B | Total Duration: 1956.43 ms
==============================================================
```

---

## 6. Associated Artifacts & Code Links

| Thành phần | Đường dẫn | Vai trò |
| :--- | :--- | :--- |
| **Gói điều phối Prefect 3 v2** | [`src/acdp/v2/flow/medallion_pipeline.py`](../../src/acdp/v2/flow/medallion_pipeline.py) | Hiện thực hóa 5 `@task` + `@flow` + CLI `--dry-run` / `--direct` / `--ephemeral` |
| **Khởi tạo gói lười (`__getattr__`)** | [`src/acdp/v2/flow/__init__.py`](../../src/acdp/v2/flow/__init__.py) | Tránh cảnh báo `runpy` khi gọi `-m acdp.v2.flow.medallion_pipeline` |
| **Bộ kiểm thử tự động (8 kịch bản)** | [`tests/test_medallion_pipeline_v2.py`](../../tests/test_medallion_pipeline_v2.py) | Kiểm chứng AST, E2E dry-run, fail-fast ODCS, live R2 mock, retry thật trên Prefect 3 |
| **Báo cáo trực quan (HTML)** | [`TASK-OPS-05-prefect-v2-orchestration-and-manifest-visual-dossier.html`](./TASK-OPS-05-prefect-v2-orchestration-and-manifest-visual-dossier.html) | Báo cáo 3 tầng Tailwind + Mermaid + Chart.js |
| **Báo cáo chính & Lộ trình đóng** | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), [`tlcn-final-closure-plan.md`](../tasks/tlcn-final-closure-plan.md) | Đã đồng bộ Bảng 3.3, Mục 3.8.1 (lỗi P0 #7) và trạng thái đóng |
| **Sổ cái Task (`DIR-018`)** | [`docs/tasks/task-registry.md`](../tasks/task-registry.md) | Cập nhật trạng thái `Done` |

---

## 7. Search Provenance & Verifiable References (`DIR-020`)

| # | Search Query (`search_web`) | Purpose | Verified Canonical URL / DOI | Link Check Status |
| :---: | :--- | :--- | :--- | :---: |
| 1 | `Prefect 3 flow task retries testing prefect_test_harness documentation 2025 2026` | Kiểm chứng mẫu kiểm thử Prefect 3, cơ chế `retries` qua engine thật so với `.fn()` | https://docs.prefect.io/v3/how-to-guides/workflows/test-workflows | `HEALTHY` |
| 2 | `"docs.prefect.io/v3" flows tasks retries testing` | Xác nhận cú pháp `@flow`, `@task(retries=..., retry_delay_seconds=...)` trên Prefect 3.x | https://docs.prefect.io/v3/concepts/flows | `HEALTHY` |
| 3 | `"docs.prefect.io/v3" flows tasks retries testing` | Xác nhận đặc tả tác vụ nguyên tử `@task` và quản lý trạng thái trên Prefect 3.x | https://docs.prefect.io/v3/concepts/tasks | `HEALTHY` |
| 4 | `OpenLineage RunEvent dataset facet object model specification` | Đối chiếu mô hình `PipelineRunManifest` và `StageExecutionRecord` trong `run_manifest.py` | https://openlineage.io/docs/spec/object-model/ | `HEALTHY` |
