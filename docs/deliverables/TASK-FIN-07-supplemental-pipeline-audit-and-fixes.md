# `TASK-FIN-07`: Hoàn thiện Source 1/2, chạy pipeline bổ sung (Zero Data Loss), audit 35 nguồn & vá lỗi phân trang / AdaptiveCrawler / ER / `display_url`

| Thuộc tính | Giá trị |
| :--- | :--- |
| Mã tác vụ | `TASK-FIN-07` (Cycle 12 — TLCN Phase 1) |
| Trạng thái | Hoàn thành (`done`) |
| Ngày hoàn tất | `2027-01-02` |
| Phụ trách | Do Kien Hung (`darktheDE`) & Nguyen Van Quang Duy (`QuangDuyReal`) |
| Run Manifest R2 | `acdp-v2-supp-20270102T062754Z` (`manifests/latest_run_manifest.json`) |
| Tệp mã nguồn chính | [`silver_transform.py`](../../src/acdp/v2/silver_transform.py), [`bronze_crawl.py`](../../src/acdp/v2/bronze_crawl.py), [`data_contracts.py`](../../src/acdp/v2/data_contracts.py), [`discovery_sources.py`](../../src/acdp/v2/discovery_sources.py), [`entity_resolution.py`](../../src/acdp/v2/entity_resolution.py), [`competitions.py`](../../src/acdp/api/schemas/competitions.py), [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py), [`page.tsx`](../../apps/web/app/competitions/page.tsx), [`CompetitionCard.tsx`](../../apps/web/components/competitions/CompetitionCard.tsx), [`[key]/page.tsx`](../../apps/web/app/competitions/%5Bkey%5D/page.tsx), [`TeamSummarySheet.tsx`](../../apps/web/components/teams/TeamSummarySheet.tsx) |
| Kiểm thử liên quan | [`test_pipeline_audit_fin04.py`](../../tests/test_pipeline_audit_fin04.py), [`test_entity_resolution_dq04.py`](../../tests/test_entity_resolution_dq04.py), [`test_data_contracts_dq03.py`](../../tests/test_data_contracts_dq03.py) |

---

## 1. Tóm tắt điều hành, audit Source 1 / Source 2 và 3 bản vá trọng tâm

Đợt kiểm toán và chạy pipeline bổ sung ngày `2027-01-02` đảm bảo không mất bất kỳ dữ liệu hiện có nào (`38` Bronze HTML, `45` dòng Delta `v2`, `488` điểm vector Qdrant), đồng thời hoàn tất kiểm tra và vá 4 lỗ hổng **Source 1 / Source 2** cùng 3 lỗi vận hành thực tế được phát hiện trong quá trình chạy.

| Nhóm hạng mục | Vấn đề gốc phát hiện | Giải pháp triển khai | Tệp thay đổi |
| :--- | :--- | :--- | :--- |
| **`C02_SQL` vs Python `C02`** | Python cho phép bài viết sâu của trang tổng hợp, nhưng DuckDB SQL `C02_SQL` vẫn chặn toàn bộ `AGGREGATOR_HOSTS` | Đồng bộ SQL với Python: chấp nhận bài viết/bài báo có path sâu, chỉ chặn trang chủ gốc của aggregator | [`data_contracts.py`](../../src/acdp/v2/data_contracts.py) |
| **Facebook post làm Source 1** | `SOCIAL_OR_FORM_HOSTS` chặn cứng toàn bộ liên kết Facebook kể cả bài phát động cụ thể | Bổ sung `is_specific_facebook_post_url()` cho phép bài viết/sự kiện cụ thể (`/posts/`, `/events/`, `/share/`, `/pfbid`, ≥2 segment) làm Source 1; tiếp tục chặn trang chủ gốc, Google Form và link rút gọn | [`silver_transform.py`](../../src/acdp/v2/silver_transform.py), [`data_contracts.py`](../../src/acdp/v2/data_contracts.py) |
| **Kiểm chứng Source 2 trong Source 1** | `apply_post_llm_guards()` nhánh `else` tin URL do LLM trả về mà không kiểm tra có xuất hiện trong Source 1 | Lưu `source_content_urls` từ HTML/JSON-LD/Markdown và thêm `is_url_grounded_in_source1()`, `extract_verified_source2_url()`; tự loại URL ngoài Source 1 | [`silver_transform.py`](../../src/acdp/v2/silver_transform.py) |
| **Crawl 2-hop sang Source 2 & Discovery 2027** | `AdaptiveCrawler` không tự follow link Source 2; 12 truy vấn Tier 2 cố định năm `2026` | Thêm `--follow-source2` (1-hop) gắn metadata `source1_url`; mở rộng truy vấn Discovery sang `(2026 OR 2027)` | [`bronze_crawl.py`](../../src/acdp/v2/bronze_crawl.py), [`discovery_sources.py`](../../src/acdp/v2/discovery_sources.py) |
| **Phân trang `/competitions`** | FE gán cứng `page_size=50`, bỏ qua `searchParams.page`, không render điều hướng trang (`50 / 55`) | Đổi `PAGE_SIZE = 24`, đọc `sp.page`, hiển thị nhãn `Hiển thị 1–24 / 55 cuộc thi · Trang 1/3`, thêm `<nav aria-label="Phân trang danh sách cuộc thi">` bảo toàn bộ lọc | [`page.tsx`](../../apps/web/app/competitions/page.tsx) |
| **Tương thích `litellm` / `crawl4ai`** | Bản cài `litellm 1.108.2` cục bộ bị lệch file nội bộ gây `ImportError: DEFER_PYDANTIC_BUILD` khiến `AdaptiveCrawler` rơi về fallback 1 trang | Nâng cấp và cài lại sạch `litellm 1.116.0` qua `uv lock --upgrade-package litellm` và `uv sync --all-extras --dev --reinstall-package litellm` | `pyproject.toml`, `uv.lock` |
| **ER cross-match & `display_url`** | ER chưa đối chiếu `official_rules_url` (bỏ lọt bản trùng Cyber Solutions Challenge 2026); `normalize_canonical_url()` bỏ `www.` làm apex OLP timeout | Thêm Rule `R2B_RULES_URL_CROSS_MATCH` (loại host rác Canva/Facebook/PDF); thêm trường `display_url` đọc `silver_competitions_meta.source_url` khi trùng canonical URL (0 đổi schema Gold / 0 đổi `competition_key`) | [`entity_resolution.py`](../../src/acdp/v2/entity_resolution.py), [`competitions.py`](../../src/acdp/api/schemas/competitions.py), [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py), [`CompetitionCard.tsx`](../../apps/web/components/competitions/CompetitionCard.tsx), [`[key]/page.tsx`](../../apps/web/app/competitions/%5Bkey%5D/page.tsx), [`TeamSummarySheet.tsx`](../../apps/web/components/teams/TeamSummarySheet.tsx) |

---

## 2. Measured Benchmarks & kiểm chứng từng tầng (trước / sau)

| Tầng / chỉ số đo | Trước `TASK-FIN-07` | Sau `TASK-FIN-07` | Kết quả kiểm chứng |
| :--- | :---: | :---: | :--- |
| **Discovery 3 tầng** | `25` ứng viên (2026-11-23) | `40` ứng viên (`203` raw, `tavily=5` / `2.0%`, `exa=5` / `0.8%`) | Upload `bronze/_discovery/year=2027/month=01/day=02/manifest_1798870907.json` |
| **Bronze v2 `.html` (DQ-01)** | `38` file / `35` domain (`17.998 MB`) | `52` file / `42` domain (`21.820 MB`) | `PASS` (`52/52` = `100.0%`, `0` trùng lặp, `Silver 55/55 -> Bronze`) |
| **Silver Delta Lake (`delta-rs 1.7.0`)** | `v2` (`45` dòng: `25` thật + `20` mock 2027) | `v3` (`55` dòng: `35` thật + `20` mock 2027) | `MERGE` `559 ms`: `added_keys=10, removed_keys=0, changed=0, unchanged=45` |
| **Silver Parquet (ZSTD + ODCS)** | `45` / `146` / `129` | `55` cuộc thi / `156` giải thưởng / `151` mốc timeline | `0` lỗi `C01–C12` và `C02_SQL` (đã chấp nhận deep article URL) |
| **Gold Star Schema (15 Parquet)** | `45` (`open=12, upcoming=9, closed=24`) · `7,842,383,680 VND` | `55` (`open=14, upcoming=10, closed=31`) · `10,087,383,680 VND` | DQ-05 `50/50` Core, `19/19` BQ, `4/4` Legacy Views (`807.23 ms`) |
| **Qdrant Cloud (`acdp_competitions_bge_m3`)** | `488` điểm (`45/45` key) | `616` điểm (`55/55` key, `+128` chunk) | `missing=0, orphans=0, bad_url=0`, không xóa điểm cũ |
| **`AdaptiveCrawler` live smoke test** | Fallback 1 trang (`DEFER_PYDANTIC_BUILD`) | `Adaptive=1, Fallback=0` (`3` trang, `264,989 B`) | `Validation Score: 50.02%`, `Is Sufficient?: Yes (Validated)` (`118.19 s`) |
| **Pytest + Ruff** | `50` pass (Phase 1) | `60 passed, 15 warnings` (`28.31 s`) | `ruff check src/ tests/`: `All checks passed!` |
| **Frontend Typecheck & Build** | Chưa phân trang (`50/55`) | `PAGE_SIZE = 24` · `12` app routes | `tsc --noEmit`: `0` lỗi · `next build`: `5.7 s` |
| **RTM, CI Gate & OWASP** | `293` cột, `4` stage, `8` gate | `293/293` cột (`0` orphan), `4/4` CI (`5052.11 ms`), `8/8` OWASP | `ACTIVE_E2E=218`, `40/40` API, `11/11` UI |
| **Live RAG `query_rag`** | Chưa có dữ liệu 2027 mới | GEFE 2027 `grounded=True` (`11,229 ms`) · UIT 2026 `grounded=True` (`4,782 ms`) | Đúng hạn `25/01/2027`, quỹ giải `2.000.000.000 VNĐ` |

### Danh sách 10 cuộc thi mới nạp bổ sung (bảo toàn 100% 45 dòng cũ)

| # | Tên cuộc thi | Status | Hạn ĐK | Cơ chế Source 1 / Source 2 | HTTP nguồn chính |
| :-: | :--- | :---: | :---: | :--- | :---: |
| 1 | GEFE 2027 Humanlog Hackathon (`2 tỷ VND`) | `open` | `25/01/2027` | Source 1 trên YBox → Source 2 trên InnoEx | `200` / `200` |
| 2 | SETA International Agentic AI Hackathon 2026 | `upcoming` | `24/05/2026` | Source 1 trên YBox → Source 2 microsite SETA | `200` / `502` |
| 3 | Grab The Future Hackathon 2026 | `upcoming` | `07/06/2026` | Giữ đúng bài viết sâu Source 1 trên YBox | `200` |
| 4 | Hack4Biz Competition 2026 | `upcoming` | `22/11/2026` | Giữ đúng bài viết sâu Source 1 trên YBox | `200` |
| 5 | Cuộc thi Olympic Trí tuệ nhân tạo Quốc tế (IAIO) 2027 | `upcoming` | — | Bài thông báo Viện CNTT (VAST) | `200` |
| 6 | IT Got Talent 2026 | `open` | `23/12/2026` | Trang chính thức HUTECH | `200` |
| 7 | VNPT AI Hackathon 2026 | `closed` | `23/12/2026` | Bài phát động Trường Công nghệ NEU | `200` |
| 8 | DS2S Hackathon 2026 | `open` | — | Cổng tin đào tạo USSH (ĐHQGHN) | `200` |
| 9 | MLAI Hackathon 2026 | `closed` | `15/09/2026` | Web app sự kiện trên Vercel | `200` |
| 10 | Cuộc thi Trí tuệ nhân tạo – Khoa CNTT (NTTU) 2026 | `closed` | `01/02/2026` | Thông báo Khoa CNTT NTTU | `200` |

### Tổng hợp audit HTTP trực tiếp 35 nguồn thật

1. **25 nguồn thật hiện hữu**: `22/25` trả HTTP `200 OK`. Ba ngoại lệ gồm: bài thông báo Olympic/ICPC 2026 trên cổng HaUI (mục #68261) trả HTTP `404` sau đợt crawl `2026-11-23`; cổng AI Challenge TP.HCM bị `ConnectTimeout`; tên miền apex của Olympic Tin học Sinh viên Việt Nam bị `ConnectTimeout` nhưng bản có tiền tố `www.` trả HTTP `200 OK` (đã khắc phục trên UI qua `display_url`).
2. **10 nguồn thật mới**: `9/10` nguồn chính trả HTTP `200 OK`. Riêng microsite Source 2 của SETA trả HTTP `502`, trong khi bài giới thiệu Source 1 trên YBox vẫn hoạt động HTTP `200 OK`.
3. **Các giới hạn ghi nhận thêm**: `IT Got Talent 2026` còn gắn `open` từ LLM dù hạn `23/12/2026` đã qua; MotherDuck Cloud gặp lỗi DNS cục bộ tạm thời (`Misformatted DNS reply`), trong khi DuckDB `httpfs` trực tiếp lên R2 hoạt động bình thường; Render Free giữ cache `gold=45` cho đến khi hết TTL hoặc refresh tại `/admin` và deploy nhánh `main`.

---

## 3. Manual test & advisor demo runbook

### Lệnh kiểm thử và kiểm định tự động (PowerShell)

```powershell
uv run pytest tests/test_entity_resolution_dq04.py tests/test_pipeline_audit_fin04.py tests/test_silver_delta_and_quality.py tests/test_data_contracts_dq03.py tests/test_gold_star_schema.py tests/test_rtm_qa02.py tests/test_frontend_ux_and_root_sync.py -q
uv run ruff check src/ tests/
uv run python -m acdp.v2.bronze_validate
uv run python -m acdp.v2.delta_storage history --limit 5
uv run python -m acdp.v2.gold_validate --audit-r2
uv run python -m acdp.v2.rtm_audit
uv run python -m acdp.v2.ci_data_gate --run-all
uv run python -m acdp.v2.bronze_crawl --url https://codetour.org/
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
```

### Kết quả thực tế đã ghi nhận (verbatim captured outputs)

```text
60 passed, 15 warnings in 28.31s
All checks passed!

Objects         : 123 total (v2_html=52 across 42 domains, v1_legacy=59, system=12)
v2 Payload Size : 22,880,354 B (21.820 MB)
Downstream Link : Silver 55/55 -> Bronze | Gold 55/55 -> Silver
Overall Status  : PASS

DELTA DIFF v2->v3: {"from_version": 2, "to_version": 3, "added_keys": 10, "removed_keys": 0, "changed": 0, "unchanged_count": 45}
GOLD DQ-05: passed=True core=50/50 bq=19/19 views=4 ms=807.23
QDRANT PARITY AUDIT: total_points=616 unique_keys=55 gold_keys=55 missing=0 orphans=0 bad_url=0 status_patched_pts=0

Total URLs      : 1 (OK: 1 | Adaptive: 1 | Fallback: 0 | Fail/Skip: 0)
Total Pages     : 3 | Total Raw HTML: 264,989 B (0.253 MB) | Validation Score: 50.02%

TASK-QA-02 RTM: Status: PASSED | Columns Audited: 293 (Silver=65, Gold=146, OLTP=82) | Unexplained Orphan Columns: 0
TASK-QA-08 OFFLINE MEDALLION DATA VALIDATION GATE | Status: PASSED (4/4 stages) | Elapsed: 5052.11 ms

QUERY='Olympic Tin học' -> canon=olp.vn (apex, đã giữ nguyên competition_key) | display=https://www.olp.vn/
QUERY='GEFE 2027' -> canon=https://humanlog.innoex.vn | display=https://humanlog.innoex.vn

▲ Next.js 16.4.6 (Turbopack) | Compiled successfully in 5.7s | 12 routes
```

### Kịch bản demo trực tiếp với giảng viên hướng dẫn

1. Mở `/competitions` sau khi deploy nhánh `main` để kiểm tra nhãn `Hiển thị 1–24 / 55 cuộc thi · Trang 1/3` và chuyển trang `1 → 2 → 3` khi đang bật bộ lọc.
2. Tìm `Olympic Tin học`, bấm nút **Nguồn tham khảo** để xác nhận liên kết mở đúng `https://www.olp.vn/` (HTTP `200 OK`) trong khi `competition_key` không đổi.
3. Mở `/copilot` và hỏi hạn đăng ký, quỹ giải của **GEFE 2027 Humanlog Hackathon** để xác nhận câu trả lời có căn cứ kèm trích dẫn `https://humanlog.innoex.vn`.

---

## 4. Search provenance & verifiable references (`DIR-020`)

| Truy vấn tìm kiếm đã chạy | Tài liệu / nguồn xác minh | URL chính thức đã kiểm chứng |
| :--- | :--- | :--- |
| `"DEFER_PYDANTIC_BUILD" "litellm.constants" ImportError` | Tài liệu LiteLLM (Pydantic deferred build) | <https://docs.litellm.ai/> |
| `site:edu.vn ("olympic tin học" OR "lập trình sinh viên") (2026 OR 2027)` | Olympic Tin học Sinh viên Việt Nam (bản `www.` sống `200 OK`) | <https://www.olp.vn/> |
| `("hackathon" OR "datathon") ("Vietnam" OR "TP.HCM") (2026 OR 2027)` | GEFE 2027 Humanlog Hackathon (Source 2 từ Source 1 YBox) | <https://humanlog.innoex.vn/vi> |
| `site:edu.vn ("phát động cuộc thi" OR "hackathon") (CNTT OR AI) (2026 OR 2027)` | HUTECH IT Got Talent 2026 | <https://itgottalent.hutech.edu.vn/> |
| `("AI hackathon" OR "data challenge") ("Việt Nam" OR "Vietnam") (2026 OR 2027)` | MLAI Hackathon 2026 (Web app chính thức) | <https://hackathon-web-eight.vercel.app/> |
| `curated_seed: codetour.org` | Code Tour 2026 (`AdaptiveCrawler` smoke test 3 trang) | <https://codetour.org/> |
| `UIT Data Science Challenge 2026` | Cổng thông tin UIT (RAG citation smoke test) | <https://www.uit.edu.vn/bai-viet/chinh-thuc-khoi-dong-cuoc-thi-uit-data-science-challenge-2026> |
| `ACDP Production Web Portal` | Giao diện triển khai thực tế trên Vercel | <https://acdp-platform.vercel.app> |
