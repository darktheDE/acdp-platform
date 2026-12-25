# `TASK-FIN-04`: Kiểm toán Từng Layer, Tích hợp Delta Lake Silver, Chạy lại Full Pipeline Dữ liệu Thật & Bộ Mock Data Phái sinh 2027

- **Mã tác vụ**: `TASK-FIN-04` (Cycle 12 — TLCN Phase 1, thực thi chỉ thị `DIR-027`)
- **Trạng thái**: Hoàn thành (`done`) — Đã nghiệm thu toàn trình trên Cloudflare R2, Qdrant Cloud, Render Free & Vercel Hobby
- **Ngày hoàn tất**: `2026-12-25`
- **Phụ trách**: Do Kien Hung (`darktheDE`) & Nguyen Van Quang Duy (`QuangDuyReal`)
- **Các tệp mã nguồn & kiểm thử chính**:
  - [`src/acdp/v2/bronze_crawl.py`](../../src/acdp/v2/bronze_crawl.py)
  - [`src/acdp/v2/silver_transform.py`](../../src/acdp/v2/silver_transform.py)
  - [`src/acdp/v2/delta_storage.py`](../../src/acdp/v2/delta_storage.py)
  - [`src/acdp/v2/gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py)
  - [`src/acdp/v2/rag_ingest.py`](../../src/acdp/v2/rag_ingest.py)
  - [`src/acdp/v2/mock_seed.py`](../../src/acdp/v2/mock_seed.py) *(mới)*
  - [`src/acdp/v2/flow/medallion_pipeline.py`](../../src/acdp/v2/flow/medallion_pipeline.py)
  - [`src/acdp/api/services/gold_queries.py`](../../src/acdp/api/services/gold_queries.py)
  - [`src/acdp/api/services/rag_service.py`](../../src/acdp/api/services/rag_service.py)
  - [`src/acdp/api/routers/admin.py`](../../src/acdp/api/routers/admin.py)
  - [`tests/test_pipeline_audit_fin04.py`](../../tests/test_pipeline_audit_fin04.py) *(mới)*
  - [`tests/test_silver_transform_v2.py`](../../tests/test_silver_transform_v2.py)

---

## 1. Tóm tắt Điều hành & Bảng Audit Trước / Sau Theo Từng Layer

Đợt kiểm toán chỉ đọc đầu phiên phát hiện **12 lỗi nghiệp vụ và tích hợp thực tế** xuyên suốt Bronze → Silver/Delta Lake → Gold → Qdrant → Serving API. Toàn bộ lỗi đã được vá trước khi chạy lại full pipeline, đồng thời bổ sung **4 nguồn cuộc thi thật mới**, **tích hợp hoàn chỉnh Delta Lake (`delta-rs 1.7.0`) trên R2** và phái sinh **20 cuộc thi mô phỏng mùa 2027** (`12 open`, `8 upcoming`) có kiểm soát.

| Hạng mục kiểm toán | Trước `TASK-FIN-04` | Sau `TASK-FIN-04` | Trạng thái |
| :--- | :--- | :--- | :---: |
| **Bronze v2 `.html` (bất biến)** | `34` file / `32` domain (`16.531 MB`) | **`38` file / `35` domain (`17.998 MB`)**, `100%` DQ-01 PASS | ✅ Đạt |
| **Silver Delta Lake (`s3://acdp-lakehouse/silver/delta/competitions`)** | `0` object (chưa nối vào pipeline) | **`v0` (25 thật) → `v1` (+20 mô phỏng = 45) → `v2` (+14d Time Travel)** | ✅ Đạt |
| **Dữ liệu thật sau lọc & ER** | `24` cuộc thi (lẫn `MARKETING ARENA`, trùng VinUni) | **`25` cuộc thi thật duy nhất** (loại 7 ngoài phạm vi + 3 repost trùng) | ✅ Đạt |
| **URL sai do bắt nhầm outbound/footer** | `4` (`ntu.edu.sg`, `tracuu.citd.edu.vn`, `jst-haui.vn`, `mic.gov.vn`) | **`0`** (giữ đúng URL nguồn đã cào) | ✅ Đạt |
| **Dữ liệu mô phỏng phái sinh (`mock_seed.py`)** | Chưa có (`open=0` nếu hết hạn) | **`20` bản ghi `(Mô phỏng 2027)`** (`12 open` + `8 upcoming`, ODCS `0` lỗi) | ✅ Đạt |
| **Gold Star Schema (15 Parquets)** | `24` dòng cũ, sai trạng thái động, trùng Qualcomm/VinUni | **`45` dòng** (`closed=24`, `upcoming=9`, `open=12`), `0` URL lỗi, BTC sạch | ✅ Đạt |
| **Qdrant Cloud (`acdp_competitions_bge_m3`)** | `581` điểm cũ (chứa `19` điểm Marketing, `69` điểm `ntu.edu.sg`) | **`488` điểm sạch** (dọn **`174` point mồ côi**), khớp 1-1 **`45/45`** với Gold | ✅ Đạt |
| **Run Manifest (`manifests/latest_run_manifest.json`)** | `0` object trên R2 | **`acdp-v2-fin04-20261225T005755Z-64f6e4bb`** | ✅ Đạt |

### Danh mục 12 lỗi nghiệp vụ đã vá triệt để

1. **`L1-01` (`bronze_crawl.py`)**: Gỡ `marketingarena.vn` và `vbic.vn` khỏi `DEFAULT_URLS`.
2. **`L2-01` (`silver_transform.py`)**: Thêm `v2_html_only=True` vào `_select_bronze_snapshots()` để không trộn 59 file v1 legacy gây nhân đôi cuộc thi.
3. **`L2-02` (`silver_transform.py`)**: Khi `target_date=None`, gom snapshot `.html` mới nhất theo `(domain, source_url)` trên tất cả các ngày thay vì chỉ lấy 1 ngày cuối (tránh rơi dữ liệu khi `idempotent-skip`).
4. **`L2-03` (`silver_transform.py`)**: Bổ sung `HARD_NON_TECH_EXCLUSION_TERMS` chặn cứng `marketingarena.vn` và `_is_school_only_title()` chặn cứng `Tin học trẻ` (khối phổ thông) ở cả Pre-LLM và Post-LLM.
5. **`L2-04` (`gold_star_schema.py`)**: `load_silver_competitions_from_r2()` gom theo `(domain, source_url)` thay vì chỉ `domain`.
6. **`L2-05` (`delta_storage.py`, `medallion_pipeline.py`)**: Bổ sung `AWS_CONDITIONAL_PUT="etag"` cho Cloudflare R2, thêm tùy chọn `replace_all=True`, nối `write_or_merge_competitions()` vào Task 2 của Prefect flow.
7. **`L2-06` (`gold_star_schema.py`)**: Sửa `export_silver_parquet()` dùng `tier_rank` tuần tự (`tier_idx`) thay vì `p.tier_rank or tier_idx` — sửa triệt để lỗi ODCS `C10(6)` trùng hạng giải thưởng ở `UIT Data Science Challenge 2026`.
8. **`L3-01` (`gold_star_schema.py`, `gold_queries.py`)**: Mở rộng `resolve_effective_registration_status()` hỗ trợ fallback `timeline_end_dates`, chuỗi ngày thiếu năm (vd. `"November 16"`), trạng thái `unknown` có `event_end` đã qua hạn, và truyền `event_end_raw` từ API.
9. **`L4-01` (`rag_ingest.py`)**: Nạp tài liệu Qdrant khớp 1-1 với Gold (tổng hợp Markdown sạch cho bản ghi mô phỏng Demo 2027), thêm `prune_orphan_qdrant_points()` tự động dọn point mồ côi.
10. **`L4-02` (`rag_service.py`)**: Sửa alias `tracuu.citd.edu.vn` → `uit.edu.vn` trong `_COMPETITION_ALIAS_RULES`.
11. **`L4-03` (`rag_ingest.py`)**: Tăng `timeout=60` cho `QdrantClient` và thêm retry `3` lần với `batch_size=16` để khắc phục `httpx.WriteTimeout` khi upsert vector 1024 chiều lên Qdrant Cloud.
12. **`L5-01` (`admin.py`)**: Gọi `invalidate_gold_catalog_cache()` khi admin làm mới cache (`all`, `duckdb_r2`, `rag`).

---

## 2. Measured Benchmarks & Verification Evidence

| Giai đoạn / Metric | Chỉ số đo thực tế | Ghi chú / Kết quả |
| :--- | :---: | :--- |
| **Bronze Supplemental Crawl (Crawl4AI)** | `97.26 s` (`19.45 s`/URL) | `4/5` OK (`+1.466 MB` HTML); `forum.uit.edu.vn` timeout |
| **Bronze DQ-01 Validation (`bronze_validate`)** | `17 s` (`38/38` PASS) | `17.998 MB`, `0` duplicate groups, `Silver 45/45 -> Bronze`, `Gold 45/45 -> Silver` |
| **Silver Hybrid Extraction (`--extract`)** | `2m 50s` (`37` snaps) | `7` dropped pre-LLM, `2` ER-merged, `28` extracted → bỏ `3` repost trùng → **`25` thật** |
| **Delta `v0` WRITE (25 thật, R2)** | `157 ms` | `s3://acdp-lakehouse/silver/delta/competitions` (`0` lỗi ODCS `C01–C08`) |
| **Delta `v1` MERGE (+20 mock, R2)** | `270 ms` | `total_rows=45` (`12 open`, `8 upcoming` mùa 2027) |
| **Delta `v2` MERGE (+14d Time Travel, R2)** | `627 ms` | `AI Arena Viet Nam 2027 (Mô phỏng 2027)`: `2027-01-18` → `2027-02-01` |
| **Gold DQ-05 Audit (`gold_validate --audit-r2`)** | `1009.97 ms` | **`50/50` Core Checks**, **`19/19` BQ**, **`4/4` Legacy Views**, drift **`0.01 VND`** |
| **Gold Tổng giá trị giải thưởng** | `7,842,383,680 VND` | Khớp tuyệt đối Silver = Gold Fact = KPI Overview |
| **Qdrant Cloud Resume + Prune** | `1m 48s` (`173` chunks) | Quét `662` → xóa **`174` orphans** → còn **`488` points** (`45/45` unique keys, `0` URL lỗi) |
| **Render Free Wake + `/api/v1/health`** | `33,817.2 ms` (wake) | `HTTP 200`, `pg=up`, `duck=up`, `qdrant=up`, `gold=45` |
| **Warm Latency `/api/v1/health`** | `p50=206.7 ms` (`p95=471.1 ms`) | `3/3` OK |
| **Warm Latency `/api/v1/analytics/overview`** | `p50=97.0 ms` (`p95=100.5 ms`) | `3/3` OK |
| **Warm Latency `/api/v1/competitions?size=20`** | `p50=98.3 ms` (`p95=104.2 ms`) | `3/3` OK |
| **Vercel SSR + Proxy + Security Gate** | `5/5` pages, **`8/8` OWASP gates** | `/api/v1/health` proxy `265.17 ms` (`gold=45`), `/openapi.json` `404` |
| **Live RAG `query_rag` (UIT 2026 / Open 2027)** | `7,490 ms` / `2,417 ms` | `grounded=True`, đúng nguồn `uit.edu.vn`, `0` URL lỗi |
| **Pytest + Ruff (`tests/test_pipeline_audit_fin04.py` + suite)** | `3.66 s` (`26/26` PASS) | `ruff check`: `All checks passed!` |

---

## 3. Bộ Dữ liệu Thật Bổ sung & Mock Data Phái sinh Có Kiểm soát (`mock_seed.py`)

- **Dữ liệu thật bổ sung (`Delta v0`, 25 cuộc thi duy nhất)**: Gồm `24 closed` và `1 upcoming` (`Qualcomm Vietnam Innovation Challenge 2027`), bổ sung mới `Global Hackathon 2026` (FPT), `Cuộc thi “TDTU Vibe Coding” mở rộng năm 2026` (redirect `200 OK` về `citt.tdtu.edu.vn`), và `Olympic Tin học Sinh viên Việt Nam lần thứ 35 & Olympic AI & ICPC 2026` (`olp.vn`).
- **20 cuộc thi mô phỏng mùa 2027 (`Delta v1` & `v2`)**: Sinh từ dữ liệu thật `v0` bằng [`src/acdp/v2/mock_seed.py`](../../src/acdp/v2/mock_seed.py), gắn nhãn minh bạch `(Mô phỏng 2027)` / `[Dữ liệu mô phỏng Demo 2027]`, `extractor_model="mock_seed_v2_derived"`, kế thừa `bronze_key` thật để giữ truy vết `45/45`:
  - `12 open`: hạn đăng ký rải đều từ `2027-01-18` đến `2027-03-25` (riêng `AI Arena Viet Nam 2027 (Mô phỏng 2027)` được gia hạn lên `2027-02-01` ở `Delta v2`).
  - `8 upcoming`: hạn đăng ký từ `2027-03-22` đến `2027-07-26`.
  - Hỗ trợ lệnh `--restore-real --rebuild-gold` quay về 100% `25` cuộc thi thật (`v0`) bất cứ lúc nào.

---

## 4. Manual Test & Advisor Demo Runbook

### Kiểm tra tự động & Delta Lake Time Travel (CLI)
```powershell
uv run pytest tests/test_silver_delta_and_quality.py tests/test_pipeline_audit_fin04.py tests/test_silver_transform_v2.py tests/test_gold_star_schema.py tests/api/test_rag_citations_and_scope.py -v
uv run python -m acdp.v2.bronze_validate
uv run python -m acdp.v2.gold_validate --audit-r2
uv run python -m acdp.v2.delta_storage history --limit 5
uv run python -m acdp.v2.delta_storage compare --from-version 1 --to-version 2
uv run python -m acdp.v2.prod_verify --no-strict-prod --warm-runs 3
```

### Kết quả thực tế đã ghi nhận (Verbatim Captured Outputs)
```text
======================= 26 passed, 15 warnings in 3.66s =======================
All checks passed!

Objects         : 107 total (v2_html=38 across 35 domains, v1_legacy=59, system=10)
Downstream Link : Silver 45/45 -> Bronze | Gold 45/45 -> Silver
Overall Status  : PASS

TASK-DQ-05 GOLD INTEGRITY, REFERENTIAL & SILVER RECONCILIATION (s3://acdp-lakehouse/silver+gold)
Mode: r2_read_only | Status: PASSED | Elapsed: 1009.97 ms
Core Checks : 50/50 PASSED | Failed=0
QA-02 Gold BQ: 19/19 PASSED | Legacy BI Views=4/4

PRUNE SUMMARY: {"scanned_points": 662, "deleted_orphan_points": 174, "remaining_points": 488, "dry_run": false}
FINAL QDRANT AUDIT: total_points=488 | unique_keys=45 | gold_keys=45 | bad_url_points=0

LIVE /health: 200 {"status":"ok","postgres":"up","duckdb":"up","qdrant":"up","gold_competitions_count":45}
LIVE /competitions?status=open: HTTP 200 | total=12
LIVE /competitions?status=upcoming: HTTP 200 | total=9
LIVE /competitions?status=closed: HTTP 200 | total=24
LIVE /analytics/overview KPI: {"total_competitions": 45, "open_competitions": 12, "total_prize_pool_vnd": 7842383680, "free_participation_pct": 93.3, "scholarship_competitions": 7, "avg_team_size_max": 4.0, "unique_domains": 5, "unique_organizers": 59}
```

### Kịch bản khôi phục 100% dữ liệu thật khi cần
```powershell
uv run python -m acdp.v2.mock_seed --restore-real --base-version 0 --rebuild-gold
uv run python -m acdp.v2.rag_ingest
```

---

## 5. Search Provenance & Verifiable References

### Nhật ký truy vấn tìm kiếm thực tế
1. `cuộc thi lập trình AI hackathon datathon sinh viên Việt Nam 2026 2027 website chính thức`
2. `"an toàn thông tin" OR "CTF" OR "ICPC" OR "Olympic Tin học" sinh viên Việt Nam 2026 website chính thức`
3. `"Sinh viên với An toàn thông tin" OR "Sinh viên An ninh mạng" 2026 website chính thức OR thể lệ`
4. `"Hackathon" OR "Data Science" OR "AI Challenge" đại học Bách Khoa OR PTIT OR UIT OR UEH OR FPT 2026 2027`

### Các nguồn URL chính thức đã kiểm chứng & nạp thật
- Olympic Tin học Sinh viên Việt Nam (VAIP): https://www.olp.vn/
- Cổng đăng ký OLP / Procon / ICPC Việt Nam: https://icpcvn.com/
- FPT University Global Hackathon 2026: https://daihoc.fpt.edu.vn/hcm/global-hackathon-2026-khi-nhung-goc-nhin-toan-cau-cung-kien-tao-tuong-lai/
- TDTU Vibe Coding 2026 (bài phát động & trang chính thức): https://khoahoctre.com.vn/truong-dai-hoc-ton-duc-thang-phat-dong-cuoc-thi-tdtu-vibe-coding-mo-rong-nam-2026-san-choi-ai-cho-the-he-sang-tao-tre và https://citt.tdtu.edu.vn/2026/cuoc-thi-tdtu-vibe-coding-mo-rong-nam-2026
- UIT Data Science Challenge 2026: https://www.uit.edu.vn/bai-viet/chinh-thuc-khoi-dong-cuoc-thi-uit-data-science-challenge-2026
- Qualcomm Vietnam Innovation Challenge 2027: https://qvic.vn/
- Datathon 2026: The Gridbreaker (VinUni): https://www.datathon.site/
- Production Web & API: https://acdp-platform.vercel.app và https://acdp-api.onrender.com/api/v1/health
