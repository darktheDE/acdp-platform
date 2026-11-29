# TASK-DQ-06: Lineage, Run Manifest & Kiểm thử Idempotency End-to-End

**Mã công việc:** `TASK-DQ-06` | **Chu kỳ:** Cycle 07 | **Phạm vi:** TLCN (Phase 1)  
**Tác giả:** Đỗ Kiến Hưng & Nguyễn Văn Quang Duy | **Cố vấn khoa học:** ThS. Trần Quang Khải  
**Cập nhật:** 2026-11-29 | **Trạng thái:** Hoàn thành (15/15 Gold Parquets SHA-256 khớp, 12/12 Qdrant Points khớp, 6/6 Pytest PASSED)

---

## Tóm tắt Điều hành

Trước `TASK-DQ-06`, các tầng Discovery, Bronze, Silver, Gold và Qdrant của nền tảng ACDP hoạt động rời rạc mà chưa có tệp Run Manifest thống nhất, chưa băm khóa dấu vân tay mã nguồn/prompt/schema, và chưa kiểm chứng việc chạy lại nhiều lần liên tiếp (`2x` End-to-End Idempotency). Đáng chú ý, trong quá trình kiểm thử idempotency đa mùa giải ở nhiệm vụ này, bộ kiểm thử tự động đã phát hiện một lỗi thực tế tại [`src/acdp/v2/rag_ingest.py`](../../src/acdp/v2/rag_ingest.py): hàm xóa cũ dùng `metadata.domain` khiến các cuộc thi khác mùa giải trên cùng tên miền (`Zalo AI Challenge 2025` vs `2026`, `Code Tour 2025` vs `2026`, `Data for Life 2025` vs `2026`, `DataDNA tháng 10` vs `11`) xóa đè vector của nhau (chỉ còn `8/12` điểm).

Nhiệm vụ này triển khai động cơ quản lý Run Manifest, truy vết dòng dõi hai chiều và kiểm thử Idempotency tại [`src/acdp/v2/run_manifest.py`](../../src/acdp/v2/run_manifest.py), đồng thời bổ sung móc truy vết tương thích ngược vào [`silver_transform.py`](../../src/acdp/v2/silver_transform.py), [`gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py) và [`rag_ingest.py`](../../src/acdp/v2/rag_ingest.py) (`0` gói pip mới, tuân thủ `DIR-015`).

**Kết quả thực nghiệm chính (Phương án A chỉ đọc trên R2/Qdrant Cloud + Kiểm thử Idempotency 2 lượt E2E):**

1. **Chứng minh Idempotency End-to-End qua 2 lượt chạy liên tiếp (`multi_source_and_season_batch.json`):** `16` đầu vào thô hợp nhất thành `12` thực thể cuộc thi (`Run 1: 2611.77 ms`, `Run 2: 1888.05 ms`). Ở lượt 2, Bronze bỏ qua `16/16` tệp không đổi (`skipped_unchanged`), **15/15 bảng Gold Parquet** cho cùng chữ ký SHA-256 chuẩn hóa `6facbac1db073d0b...` sau khi che dấu timestamp thực thi `loaded_at`, **12/12 điểm vector Qdrant** giữ nguyên số lượng (`12` duy nhất, `0` nhân bản) và khớp SHA-256 `a387d913eff1abc5...`, đồng thời cả 2 lượt đều đạt **50/50 Core Checks** và **19/19 Gold Business SQL** (`TASK-DQ-05`).
2. **Truy vết ngược 100% (`12/12` thực thể):** Từ bất kỳ khóa `competition_key` trên Gold hay `qdrant_point_id` trên RAG đều truy vết ngược tức thì về đúng `bronze_key`, `bronze_content_hash` (64 ký tự SHA-256), `extraction_prompt_sha256` (`b3f89f47824dd12a...`), `llm_model`, `embedding_model`, `silver_schema_sha256` (`d50eb45efc2d1aec...`) và `git_commit_sha` (`d67286b`).
3. **Kiểm toán độ phủ Lineage trên hệ thống Live (chỉ đọc R2 & Qdrant Cloud):** Trên `s3://acdp-lakehouse`, `34/34` (100%) đối tượng HTML Bronze đã có `content_hash`, `15` bảng Gold Live có snapshot tổng `6a58d04d89142edd...`, và Qdrant Cloud (`acdp_competitions_bge_m3`, `778` điểm) đã có `100/100` `source_key`, `83/100` `bronze_key` & `canonical_url` trong mẫu `100` điểm; các trường mới bổ sung từ `TASK-DQ-06` (`prompt_sha256`, `bronze_content_hash`, `competition_key`) hiện đạt `0` trên dữ liệu lịch sử trước bản cập nhật và sẽ tự động được lấp đầy ở lần chạy Silver/RAG tiếp theo.

*Tài liệu trực quan tương tác:* [TASK-DQ-06-lineage-manifest-and-idempotency-visual-dossier.html](./TASK-DQ-06-lineage-manifest-and-idempotency-visual-dossier.html)

---

## 1. Câu hỏi Nghiên cứu & Mô hình Run Manifest (3 Trục Kiểm chứng)

### 1.1 Trả lời Câu hỏi Nghiên cứu: Các trường bắt buộc để truy vết Gold/RAG về Bronze, Prompt và Model

Để một kết quả phân tích trên Gold hoặc một đoạn văn bản truy xuất từ Qdrant có thể kiểm chứng tái lập hoàn toàn (full reproducibility), mô hình `PipelineRunManifest` trong [`src/acdp/v2/run_manifest.py`](../../src/acdp/v2/run_manifest.py) quy định 4 nhóm trường bắt buộc sau:

| Nhóm trường trong `PipelineRunManifest` | Danh sách trường chuẩn (`Pydantic v2`) | Mục đích truy vết & Tái lập |
| :--- | :--- | :--- |
| **1. Định danh Chạy & Phiên bản Mã (`versions`)** | `run_id`, `batch_id`, `git_commit_sha`, `pipeline_version`, `manifest_schema_version`, `silver_schema_sha256`, `gold_schema_version`, `contract_version` | Gắn kết lượt chạy với đúng commit mã nguồn, lược đồ JSON Pydantic Silver (`SHA-256`) và hợp đồng `ODCS` (`dq03-v1`). |
| **2. Dấu vân tay AI (`ai_provenance`)** | `llm_model`, `extraction_prompt_sha256`, `embedding_model`, `embedding_dim`, `chunker_name`, `chunker_breakpoint_percentile`, `chunker_min_chunk_size` | Truy vết chính xác phiên bản `SYSTEM_PROMPT`, mô hình LLM bóc tách, mô hình embedding và cấu hình cắt đoạn SemanticChunker đã sinh vector. |
| **3. Sổ cái Từng tầng (`stages[]`, kiểu OpenLineage)** | `stage_name`, `status`, `duration_ms`, `inputs[]` (`namespace`, `uri`, `sha256`, `row_count`), `outputs[]`, `metrics` (kèm tóm tắt `TASK-DQ-05`) | Cho biết chính xác đầu vào và đầu ra ở 6 giai đoạn (`discovery`, `bronze`, `silver`, `gold`, `gold_validate`, `qdrant`). |
| **4. Ánh xạ Dòng dõi 1-1 (`competition_lineage[]`)** | `competition_key`, `gold_competition_sk`, `qdrant_point_ids[]`, `silver_md_key`, `silver_json_key`, `bronze_key`, `bronze_content_hash`, `discovery_source_url` | Hỗ trợ truy vết ngược hai chiều từ khóa Gold hoặc `point_id` của Qdrant về tệp HTML Bronze nguyên bản và `content_hash`. |

### 1.2 Ma trận Kiểm chứng Ba trục

| Trục kiểm chứng | Chuẩn tham chiếu & Lý thuyết | Cách hiện thực trong `TASK-DQ-06` | Bằng chứng thực thi |
| :--- | :--- | :--- | :--- |
| **Lý thuyết (Theory)** | Functional Data Engineering (Maxime Beauchemin: tác vụ thuần, idempotency bằng ghi đè phân vùng) & Đặc tả OpenLineage (`RunEvent`, `Inputs`, `Outputs`, `Facets`) | Mô hình hóa 6 giai đoạn như các hàm tất định trên bất biến Bronze (`content_hash`); ghi nhận `StageExecutionRecord` và hợp nhất `gold_snapshot_sha256` bằng cách che dấu trường thời gian đồng hồ (`loaded_at`) | [`src/acdp/v2/run_manifest.py`](../../src/acdp/v2/run_manifest.py) (`PipelineRunManifest`, `compute_gold_canonical_snapshot`) |
| **Thực tiễn (Practice)** | Băm SHA-256 tập dữ liệu chuẩn hóa & định danh vector `UUIDv5` kết hợp xóa theo phạm vi thực thể trước upsert trên Qdrant | Sử dụng `uuid.uuid5(NAMESPACE_URL, source_key#chunk_index)`, sửa bộ lọc xóa từ `metadata.domain` sang `metadata.competition_key` / `metadata.source_key` để không xóa nhầm mùa giải cũ, làm tròn vector ở 4 chữ số thập phân chống nhiễu float32 | [`src/acdp/v2/rag_ingest.py`](../../src/acdp/v2/rag_ingest.py) (`ingest_documents_idempotent`) |
| **Người dùng (User)** | Chạy lại pipeline cập nhật dữ liệu không tạo bản ghi trùng trên Gold Dashboard và không làm phình hay rỗng đoạn trích RAG | Xác nhận 2 lượt chạy liên tiếp giữ nguyên `12` bản ghi Gold, `12` điểm Qdrant (`0` điểm mồ côi khi tài liệu rút ngắn), và công cụ CLI `--trace` trả lời tức thì nguồn gốc mọi cuộc thi | [`tests/test_lineage_idempotency_dq06.py`](../../tests/test_lineage_idempotency_dq06.py) (`6/6 PASSED`) |

---

## 2. Kiến trúc Dòng dõi End-to-End và Cơ chế Chống Trùng Lặp Đa Tầng

```mermaid
flowchart LR
    D["1. Discovery<br>(canonical_url SHA-256)"] -->|"DiscoveryManifest"| B["2. Bronze (R2 / Store)<br>IfNoneMatch + content_hash skip"]
    B -->|"bronze_key + content_hash"| S["3. Silver Transform<br>Clean MD + ER + prompt_sha256 + schema_sha256"]
    S -->|"Silver Parquet + Contracts"| G["4. Gold Star Schema<br>15 Parquets (loaded_at masked)"]
    G -->|"TASK-DQ-05 Gate"| V["5. Gold Validate<br>50/50 Core + 19/19 BQ SQL"]
    S -->|"Clean MD"| Q["6. Qdrant Dual-Layer RAG<br>Delete by competition_key + UUIDv5 upsert"]
    G -->|"mart_competition_explorer"| Q
    V --> M["PipelineRunManifest JSON<br>Reverse Lineage + Snapshot SHA-256"]
    Q --> M
```

### 2.1 Sửa lỗi Đa mùa giải trên Qdrant phát hiện qua Kiểm thử Idempotency

Trong lần chạy thử nghiệm đầu tiên trên bộ dữ liệu đa mùa giải (`multi_source_and_season_batch.json`), bộ so sánh idempotency phát hiện Qdrant chỉ lưu được `8/12` điểm vector và biến mất các mùa giải `2025`. Nguyên nhân gốc là hàm xóa cũ tại `rag_ingest.py` lọc theo `metadata.domain` nên khi `Zalo AI Challenge 2026` chạy sau `Zalo AI Challenge 2025` trên cùng domain `challenge.zalo.ai`, lệnh xóa đã dọn luôn điểm của năm `2025`. Sau khi chuyển sang lọc xóa ưu tiên theo `metadata.competition_key` (đã mã hóa hậu tố `#season=YYYY` từ `TASK-DQ-04`) rồi mới lùi về `metadata.source_key` và `metadata.domain`, cả `12/12` cuộc thi đa mùa giải đều được bảo toàn và đạt hash đồng nhất `100%` qua 2 lượt chạy liên tiếp.

---

## 3. Benchmark thực nghiệm và kết quả kiểm chứng

Số liệu dưới đây được ghi nhận trực tiếp từ `docs/experiments/data/dq06-idempotency-report.json`, `docs/experiments/data/dq06-r2-live-lineage-audit.json` và `docs/experiments/data/dq06-benchmark-results.json`.

### 3.1 Đối soát Idempotency 2 Lượt Liên Tiếp (E2E Full 6 Stages)

| Hạng mục kiểm chứng | Lượt 1 (Run 1) | Lượt 2 (Run 2) | Kết quả đối soát |
| :--- | :--- | :--- | :--- |
| Tổng thời gian toàn luồng (`run1_ms` / `run2_ms`) | `2611.77 ms` | `1888.05 ms` | Lượt 2 nhanh hơn nhờ Bronze skip |
| Tầng Bronze (`uploaded` / `skipped_unchanged`) | `16 uploaded` | `16 skipped_unchanged` | Không ghi trùng `0` đối tượng mới |
| Tầng Silver (Thực thể sau Entity Resolution) | `12 competitions` | `12 competitions` | Khớp 100% đầu vào & `prompt_sha256` |
| Tầng Gold (`15` tệp Parquet + `TASK-DQ-05`) | `15/15` (`50/50` + `19/19`) | `15/15` (`50/50` + `19/19`) | **15/15 bảng SHA-256 giống hệt** (`6facbac1db073d0b...`) |
| Tầng Qdrant (`acdp_dq06_idempotency`) | `12 points` | `12 points` (`12` unique IDs) | **SHA-256 giống hệt** (`a387d913eff1abc5...`) |
| Truy vết ngược (`competition_key` & `point_id`) | `12/12` | `12/12` | Truy vết thành công `100%` về Bronze SHA-256 |

### 3.2 Benchmark Mở Rộng Quy Mô Manifest & Snapshot Hashing (`10 -> 500` Cuộc thi)

| Quy mô (`competitions`) | Thời gian Run 1 (`ms`) | Thời gian Run 2 (`ms`) | Băm Snapshot 15 bảng Gold (`ms`) | Tuần tự hóa Manifest (`ms`) | Kích thước Manifest (Bytes) | Khớp Gold SHA-256 | Khớp Qdrant SHA-256 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `10` | `1866.14` | `827.28` | `73.70` | `32.53` | `30,783` (`~30.1 KB`) | `True` | `True` |
| `24` | `1385.90` | `1108.47` | `78.86` | `0.42` | `53,333` (`~52.1 KB`) | `True` | `True` |
| `100` | `3117.55` | `2109.99` | `64.48` | `0.98` | `175,655` (`~171.5 KB`) | `True` | `True` |
| `500` | `20499.98` | `22262.80` | `112.73` | `4.36` | `821,663` (`~802.4 KB`) | `True` | `True` |

*(Nhận xét hiệu năng: Chi phí băm chuẩn hóa toàn bộ 15 bảng Gold Parquet chỉ tốn `112.73 ms` và ghi tệp Manifest `802.4 KB` chỉ tốn `4.36 ms` tại quy mô `500` cuộc thi — tương đương quy mô toàn bộ giai đoạn KLTN — chứng minh overhead của Run Manifest gần như không đáng kể.)*

### 3.3 Kết quả Kiểm toán Độ phủ Lineage Live (Chỉ đọc Cloudflare R2 & Qdrant Cloud)

| Tầng dữ liệu Live | Số lượng thực tế | Độ phủ khóa Lineage hiện tại | Ghi chú kỹ thuật |
| :--- | :--- | :--- | :--- |
| **Bronze R2 (`bronze/*.html`)** | `34` tệp HTML | `34/34` có `content_hash` (`100%`) | Tuân thủ đầy đủ từ `TASK-BRZ-02` / `TASK-DQ-01` |
| **Silver R2 (`silver/`)** | `26` MD + `26` JSON | `0/26` có `prompt_sha256` | Dữ liệu crawl trước bản vá `TASK-DQ-06`; batch mới tự động gắn đủ |
| **Gold R2 (`gold/*.parquet`)** | `15` bảng (`24` cuộc thi) | Snapshot tổng `6a58d04d89142edd...` | Kiểm toán chỉ đọc qua DuckDB `httpfs` thành công |
| **Qdrant Cloud (`acdp_competitions_bge_m3`)** | `778` points | Mẫu `100` điểm: `source_key=100`, `bronze_key=83`, `canonical_url=83`, `prompt_sha256=0` | `competition_key` & `prompt_sha256` sẽ được bổ sung ở đợt re-ingest kế tiếp |

### 3.4 Ma trận Kiểm thử Tự động Pytest (`tests/test_lineage_idempotency_dq06.py`)

| Tên hàm test | Kịch bản kiểm chứng | Trạng thái |
| :--- | :--- | :--- |
| `test_e2e_two_consecutive_runs_are_100pct_idempotent` | Chạy 2 lượt liên tiếp trên fixture `16 -> 12`; kiểm tra Bronze skip (`16`), Gold `15/15` + DQ-05 (`50/50`), Qdrant `12/12` | `PASS` |
| `test_qdrant_chunk_shrinkage_leaves_zero_orphan_vectors` | Rút ngắn tài liệu từ nhiều chunk xuống `1` chunk ở Run 2, xác nhận xóa sạch chunk thừa (`0` điểm mồ côi) | `PASS` |
| `test_bronze_content_mutation_changes_lineage_and_snapshot_hashes` | Thay đổi giá trị giải thưởng + HTML ở 1 cuộc thi; xác nhận cả `bronze_content_hash`, `gold_snapshot_sha256` và `qdrant_snapshot_sha256` đều đổi tương ứng | `PASS` |
| `test_reverse_lineage_trace_from_gold_key_and_qdrant_point_id` | Gọi `trace_lineage()` bằng cả `competition_key` lẫn `qdrant_point_id` để truy ngược về `bronze_key`, `content_hash`, `prompt_sha256`, `silver_schema_sha256` | `PASS` |
| `test_manifest_pydantic_validation_rejects_missing_provenance` | Tiêm digest SHA-256 sai định dạng/rỗng vào `AIProvenanceFacet` và `DatasetArtifactRef`, kiểm tra Pydantic chặn ngay (`ValidationError`) | `PASS` |
| `test_cli_idempotency_and_trace_exit_codes` | Chạy CLI `--run-idempotency-e2e` (exit `0`), `--trace` với khóa hợp lệ (exit `0`) và khóa giả (exit `1`) | `PASS` |

---

## 4. Hướng dẫn Kiểm thử Thủ công & Kịch bản Demo cho GVHD (Runbook)

### 4.1 Tiền điều kiện
- Python `3.11+` / `3.13+` đồng bộ qua `uv sync` (`0` gói phụ thuộc mới).
- Các bước pytest, E2E idempotency, trace và benchmark chạy hoàn toàn **offline**; riêng bước `--audit-r2-lineage` cần tệp `.env` hợp lệ để đọc chỉ đọc R2 và Qdrant Cloud.

### 4.2 Lịch trình Demo 5 phút và 15 phút cho Giảng viên Hướng dẫn

| Mốc thời gian | Bước demo | Lệnh thực thi | Kết quả kỳ vọng |
| :--- | :--- | :--- | :--- |
| **00:00 – 01:30** | Chạy toàn bộ bộ test Idempotency & Lineage | `uv run pytest tests/test_lineage_idempotency_dq06.py -v` | `6 passed in ~15.6s`, `0` warnings |
| **01:30 – 03:30** | Chạy đối soát 2 lượt E2E liên tiếp và sinh Run Manifest mẫu | `uv run python -m acdp.v2.run_manifest --run-idempotency-e2e --out docs/experiments/data/dq06-idempotency-report.json --manifest-out docs/experiments/data/dq06-sample-run-manifest.json` | `Bronze: 16->16 skipped`, `Gold: 15/15`, `Qdrant: 12->12 Match=True` |
| **03:30 – 05:00** | Truy vết ngược một cuộc thi (`Code Tour 2026`) từ Manifest | `uv run python -m acdp.v2.run_manifest --trace docs/experiments/data/dq06-sample-run-manifest.json --key 497aaed80fe53b77e024e2c0fbf26b4f931a267159bc5dff66d9e6c8e59a180a` | Trả về JSON đầy đủ `bronze_key`, `bronze_content_hash`, `extraction_prompt_sha256`, `qdrant_point_ids` |
| **05:00 – 15:00 (Mở rộng)** | Kiểm toán chỉ đọc hệ thống Live và chạy benchmark mở rộng `10 -> 500` | `uv run python -m acdp.v2.run_manifest --audit-r2-lineage` và `--benchmark` | Audit R2 `34` HTML / `15` Gold / `778` Qdrant points; Snapshot Gold 500 bản ghi `< 115 ms` |

### 4.3 Kết quả Đầu ra Thực tế Đã Ghi nhận (Verbatim Outputs)

**1. Kết quả chạy `--run-idempotency-e2e`:**

```text
==============================================================================================
TASK-DQ-06 E2E IDEMPOTENCY & LINEAGE VERIFICATION (multi_source_and_season_batch.json)
Status: PASSED | Run1=2611.77 ms | Run2=1888.05 ms
Bronze : Run1 uploaded=16 -> Run2 skipped_unchanged=16
Gold   : 15/15 Parquet tables SHA-256 identical | Match=True | sha256=6facbac1db073d0b... | DQ-05(R1/R2)=True/True
Qdrant : points(R1=12, R2=12, unique=12) | Match=True | sha256=a387d913eff1abc5...
Lineage: 12/12 reverse traces verified
==============================================================================================
```

**2. Kết quả truy vết ngược `--trace` trên `Code Tour 2026`:**

```json
{
  "query": "497aaed80fe53b77e024e2c0fbf26b4f931a267159bc5dff66d9e6c8e59a180a",
  "found": true,
  "match_count": 1,
  "matches": [
    {
      "matched_by": ["competition_key"],
      "run_id": "batch_multi_source_and_season_batch_run2",
      "git_commit_sha": "d67286b",
      "competition_name": "Code Tour 2026",
      "bronze_key": "bronze/codetour.org__00/year=2026/month=11/day=29/1796000000.html",
      "bronze_content_hash": "5ab9063c778015cd0d96071b591edfa3500ede2413ee12e186dfd2f312b114ed",
      "gold_competition_sk": 1,
      "qdrant_point_ids": ["8d2c6874-26f4-5df8-82d5-907d781090b1"],
      "extraction_prompt_sha256": "b3f89f47824dd12a042e6b149a48b0264fb66cb2cbce58bc53cbec0be30b3a3f",
      "llm_model": "google/gemini-3.5-flash-lite"
    }
  ]
}
```

**3. Kết quả Benchmark mở rộng quy mô (`--benchmark`):**

```text
======================================================================================================
TASK-DQ-06 LINEAGE MANIFEST & IDEMPOTENCY SCALING BENCHMARK (10 -> 500 COMPETITIONS)
------------------------------------------------------------------------------------------------------
 Scale |  Run1(ms) |  Run2(ms) |  Snap(ms) |  Ser(ms) |    Bytes | GoldEq | QdrantEq
------------------------------------------------------------------------------------------------------
    10 |   1866.14 |    827.28 |     73.70 |    32.53 |    30783 |   True |     True
    24 |   1385.90 |   1108.47 |     78.86 |     0.42 |    53333 |   True |     True
   100 |   3117.55 |   2109.99 |     64.48 |     0.98 |   175655 |   True |     True
   500 |  20499.98 |  22262.80 |    112.73 |     4.36 |   821663 |   True |     True
======================================================================================================
```

---

## 5. Hạn chế Hiện tại và Bước tiếp theo (`TASK-QA-07`)

- Dữ liệu lịch sử đã crawl trên R2 (`26` Silver JSON) và Qdrant Cloud (`778` điểm) trước thời điểm hoàn tất `TASK-DQ-06` chưa mang các trường `prompt_sha256` và `competition_key`; khi thực hiện đợt cập nhật batch tiếp theo (hoặc tái nạp Silver/Qdrant sau khi hợp nhất `TASK-DQ-04`), toàn bộ metadata truy vết mới sẽ được đồng bộ hóa lên R2 và Qdrant Cloud.
- Chuỗi Data Quality Cycle 07 (`TASK-DQ-01` đến `TASK-DQ-06`) đã khép kín đầy đủ từ Bronze → Silver → Entity Resolution → Gold Integrity → Run Manifest & Idempotency, mở đường trực tiếp cho chu kỳ đánh giá RAG (**`TASK-QA-07`**: Bộ Golden QA Set & Ngưỡng Ragas/Chống Hallucination).

---

## 6. Nguồn Tìm kiếm và Tài liệu Tham khảo (Search Provenance & References)

| Truy vấn tìm kiếm (`search_web`) | Nguồn xác thực trực tiếp (Canonical URL) | Nội dung áp dụng vào `TASK-DQ-06` |
| :--- | :--- | :--- |
| `"https://www.ssp.sh/brain/functional-data-engineering" Maxime Beauchemin` | [Functional Data Engineering: Maxime Beauchemin Summary](https://www.ssp.sh/brain/functional-data-engineering/) | Thiết kế tác vụ thuần tất định, đầu vào Bronze bất biến và cơ chế ghi đè thay thế an toàn khi chạy lại |
| `site:openlineage.io/docs/ spec object-model RunEvent` | [OpenLineage Specification: Object Model](https://openlineage.io/docs/spec/object-model/) | Chuẩn hóa cấu trúc `StageExecutionRecord`, `DatasetArtifactRef` (inputs/outputs) và các Facet phiên bản/AI |
| `site:qdrant.tech/documentation/concepts/points uuid5 idempotent` | [Qdrant Documentation: Points & Idempotent Upsert](https://qdrant.tech/documentation/concepts/points/) | Định danh tất định `uuid.uuid5` và bộ lọc xóa phạm vi thực thể (`competition_key`) trước upsert |
| `duckdb docs parquet overview sql read_parquet` | [DuckDB Parquet Overview](https://duckdb.org/docs/stable/data/parquet/overview) | Băm chuẩn hóa 15 bảng Gold Parquet cục bộ và R2 (`httpfs`) không sao chép thừa |
