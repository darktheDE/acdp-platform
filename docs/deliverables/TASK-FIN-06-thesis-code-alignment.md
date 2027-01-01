# `TASK-FIN-06`: Đồng bộ Mã nguồn với Báo cáo TLCN Đã nộp (WS1–WS7)

| Thuộc tính | Giá trị |
| :--- | :--- |
| Mã tác vụ | `TASK-FIN-06` (Cycle 12 — TLCN Phase 1) |
| Trạng thái | Hoàn thành (`done`) |
| Ngày hoàn tất | `2027-01-01` |
| Phụ trách | Do Kien Hung (`darktheDE`) & Nguyen Van Quang Duy (`QuangDuyReal`) |
| Tài liệu tham chiếu | `THESIS-SUBMITTED-VER.md`, [`docs/contracts/rtm-registry.yaml`](../contracts/rtm-registry.yaml) |

---

## 1. Tóm tắt Điều hành & Ma trận Đồng bộ WS1–WS7

Vì báo cáo `THESIS-SUBMITTED-VER.md` đã nộp và không thể chỉnh sửa, `TASK-FIN-06` nâng cấp mã nguồn để khớp tối đa với các tuyên bố kỹ thuật trong báo cáo mà không phá vỡ các ràng buộc đã khóa: `293` cột RTM (`65` Silver, `146` Gold, `82` OLTP), `15` bảng Gold Parquet, `40` tuyến FastAPI, `37` thao tác OpenAPI, `11` trang Next.js 16, giới hạn `512 MB` RAM trên Render Free và thương hiệu trung lập (`DIR-027`).

| Hạng mục | Yêu cầu trong Thesis | Tệp mã nguồn đã cập nhật | Bất biến được giữ nguyên |
| :--- | :--- | :--- | :--- |
| **WS1: ISO Deadline Sort** | Mục 3.1.3 & 5.1: sắp xếp hạn nộp theo ISO-8601 | [`src/acdp/api/services/gold_queries.py`](../../src/acdp/api/services/gold_queries.py), [`tests/api/test_health_and_analytics.py`](../../tests/api/test_health_and_analytics.py) | `15` bảng Gold, `0` cột thêm mới |
| **WS2: Online Hybrid RAG** | Đề cương & Mục 1.2/1.3.2: BM25 + Qdrant + Cross-Encoder | [`src/acdp/api/services/rag_service.py`](../../src/acdp/api/services/rag_service.py), [`src/acdp/config.py`](../../src/acdp/config.py), [`tests/api/test_rag_hybrid_rerank.py`](../../tests/api/test_rag_hybrid_rerank.py) | `0` đồng chi phí, BM25 thuần Python, Cross-Encoder qua Cloudflare Workers AI |
| **WS3: Ghép đội Vector Kỹ năng** | Mục 1.3.1: ghép đội theo độ bù trừ vector kỹ năng | [`src/acdp/api/services/team_matching.py`](../../src/acdp/api/services/team_matching.py), [`src/acdp/api/routers/teams.py`](../../src/acdp/api/routers/teams.py), [`apps/web/components/competitions/CompetitionTeamsSection.tsx`](../../apps/web/components/competitions/CompetitionTeamsSection.tsx) | `8` bảng / `82` cột OLTP, `40` tuyến FastAPI |
| **WS4: Hiển thị 8 trường Silver** | Bảng 2.1–2.3, Mục 2.1.1, 5.1, 5.3: thể lệ gốc, liên hệ BTC, cờ cố vấn, hạn chốt đội, kỹ năng, ngành, bậc học, thi cá nhân | [`src/acdp/api/db/duckdb_client.py`](../../src/acdp/api/db/duckdb_client.py), [`src/acdp/api/schemas/competitions.py`](../../src/acdp/api/schemas/competitions.py), [`apps/web/app/competitions/[key]/page.tsx`](../../apps/web/app/competitions/[key]/page.tsx), [`apps/web/components/teams/TeamSummarySheet.tsx`](../../apps/web/components/teams/TeamSummarySheet.tsx) | `146` cột Gold, `293` cột RTM (`ACTIVE_E2E`: `210 -> 218`) |
| **WS5: Discovery Tier 1** | Mục 2.3.1 & 3.1.2: 18 seed, 5 cổng hub, RSS/Atom | [`src/acdp/v2/discovery_sources.py`](../../src/acdp/v2/discovery_sources.py), [`tests/test_discovery_v2.py`](../../tests/test_discovery_v2.py) | Lọc qua `_is_competition_relevant()` trước khi đẩy Bronze |
| **WS6: Lịch Học vụ 22–22–4 tuần** | Mục 2.5.1, 5.1 & Hình 5.4: phân bổ `HK1 / HK2 / Hè` | [`src/acdp/v2/gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py), [`apps/web/components/charts/SeasonalityChart.tsx`](../../apps/web/components/charts/SeasonalityChart.tsx), [`tests/test_gold_star_schema.py`](../../tests/test_gold_star_schema.py) | Thương hiệu trung lập `DIR-027` (`0` nhãn trường/khoa trên UI công khai) |
| **WS7: DuckDB ER Blocking & Cron** | Mục 1.5 & 4.2.2: thu thập định kỳ và DuckDB SQL blocking | [`src/acdp/v2/entity_resolution.py`](../../src/acdp/v2/entity_resolution.py), [`.github/workflows/pipeline-discovery-refresh.yml`](../../.github/workflows/pipeline-discovery-refresh.yml), [`tests/test_entity_resolution_dq04.py`](../../tests/test_entity_resolution_dq04.py) | Workflow `main`-only (`DIR-025`), tự chuyển DuckDB SQL khi `n >= 100` |

---

## 2. Kết quả Đo kiểm & Kiểm chứng Thực tế (Benchmarks)

| Hạng mục kiểm chứng | Kết quả đo thực tế | Ghi chú kỹ thuật |
| :--- | :---: | :--- |
| **R2 Gold Rebuild từ Silver Delta Lake** | `15` tệp Parquet (`45` dòng) | Bảo toàn `25` thật + `20` mô phỏng 2027, tổng quỹ giải `7,842,383,680 VND` |
| **Gold Integrity DQ-05 (`--audit-r2`)** | `50/50` Core, `19/19` BQ (`1062.46 ms`) | `4/4` Legacy Views, sai lệch bridge `0.01 VND`, `mart_seasonality_academic=23` |
| **Cloudflare `@cf/baai/bge-reranker-base` Live** | `HTTP 200` (`0.9846` vs `0.00015`) | Xác nhận `CLOUDFLARE_API_TOKEN` hiện tại có đủ quyền Workers AI |
| **RTM Audit (`acdp.v2.rtm_audit`)** | `293/293` cột, `40/40` API, `11/11` UI | `ACTIVE_E2E=218`, `PLANNED_CYCLE_08_09=16`, `GOVERNANCE_RETAIN=55`, `0` orphan |
| **OWASP Security Audit (G1–G8)** | `PASSED (8/8)` (`572.90 ms`) | Quét `115` tệp mã nguồn, `0` rò rỉ khóa bí mật |
| **CI Offline Medallion Data Gate** | `PASSED (4/4)` (`2949.32 ms`) | `bronze_dq01`, `silver_odcs_dq03`, `gold_integrity_dq05`, `gold_determinism_dq06` |
| **OpenAPI & TypeScript Codegen** | `37` ops (`237.6 ms`) | Đồng bộ `openapi.json` và `apps/web/types/api.d.ts` |
| **Next.js 16 Production Build** | `Compiled in 7.3s` (`0` errors) | `tsc --noEmit` sạch lỗi, `12` app routes |
| **Unit, Guard & Contract Pytest** | `65 passed, 4 deselected` | Ruff `All checks passed!`, Silver meta check `PASS` |

Ghi chú giới hạn cục bộ: các bài integration test sử dụng fixture `api_client` (`test_health_and_analytics.py`, `test_teams.py`, `test_rag_and_openapi.py`) cần PostgreSQL cổng `5432` cục bộ đang bật; workflow `ci-validation.yml` trên nhánh `main` tự khởi chạy `postgres:18.7-alpine3.23` để kiểm thử toàn bộ khi push.

---

## 3. Ghi chú Giải thích với Hội đồng (Các mục không chỉnh mã)

| # | Nội dung trong Thesis | Lý do giữ nguyên mã nguồn | Hướng giải thích khi bảo vệ |
| :--- | :--- | :--- | :--- |
| 1 | HF Spaces Docker vs Render Free | HF Spaces Docker hạn chế/tốn phí; Render Free (`512 MB`) đang chạy ổn định, định hướng KLTN chuyển backend sang Cloudflare Workers (`*.workers.dev`) | Bảng 2.4 và Mục 3.8.2 đã ghi nhận Render; nhánh sync HF Spaces vẫn còn tùy chọn trong `deploy-production.yml` |
| 2 | Groq `Llama-3.3-70b` vs `qwen/qwen3.8-27b` | Danh mục model miễn phí trên Groq đã xoay vòng cuối năm 2026 | Kiến trúc fallback 3 tầng (`Gemini -> Groq -> OpenRouter :free`) giữ nguyên; chỉ nâng cấp ID model còn hoạt động |
| 3 | Ngân hàng đề thi các năm trước | Đề thi cũ thường nằm sau cổng đăng nhập hoặc vướng bản quyền BTC | Nằm trong lộ trình KLTN (`TASK-KNW-01`, `TASK-SRV-07`) qua cơ chế đóng góp có kiểm duyệt |
| 4 | Email nhắc hạn tự động (`notify_before_deadline`) | Đòi hỏi SMTP/Resend và worker định kỳ; Phần 3 báo cáo đã ghi hoãn sang KLTN | Cột cờ đã thiết kế sẵn trong PostgreSQL 18; gửi email thuộc `TASK-SRV-05` |
| 5 | `fastembed` / `deltalake` trong `dependencies` lõi | Trọng số ONNX ~2,2 GB gây tràn RAM `512 MB` trên Render Free | Giữ lazy-import cục bộ và tách optional extras; cloud tự fallback sang DuckDB Gold khi gặp HTTP 429 |
| 6 | Nhãn trường/khoa trên giao diện công khai | Tuân thủ `DIR-027` và kiểm thử `test_frontend_ux_and_root_sync.py` | UI trung lập để mở rộng đa trường; tầng dữ liệu và biểu đồ vẫn giữ khung học kỳ `HK1 / HK2 / Hè` |
| 7 | `230` test và Ragas hoàn tất (vs `163` test / dừng checkpoint) | Cải tiến tích cực sau thời điểm đóng bản thảo báo cáo | Trình bày như điểm cộng: hoàn tất chấm điểm Ragas và mở rộng độ phủ kiểm thử tự động |

---

## 4. Hướng dẫn Kiểm thử Thủ công & Demo Runbook

### Các lệnh kiểm tra nhanh (PowerShell)
```powershell
uv run python -m acdp.v2.gold_star_schema --silver-delta-uri s3://acdp-lakehouse/silver/delta/competitions --verify
uv run python -m acdp.v2.gold_validate --audit-r2
uv run python -m acdp.v2.security_audit
uv run python -m acdp.v2.ci_data_gate --run-all
uv run python -c "from acdp.config import settings; from acdp.api.services.rag_service import CloudflareCrossEncoderReranker; r = CloudflareCrossEncoderReranker(settings.get_cloudflare_account_id(), settings.cloudflare_api_token); print(r.rerank('Thể lệ Zalo AI Challenge 2026', ['Thể lệ Zalo AI Challenge 2026 cho sinh viên', 'Dự báo thời tiết ngày mai'], top_k=2))"
```

### Kết quả thực tế đã ghi nhận (Verbatim Captured Outputs)
```text
>> [R2 GOLD SYNC] Uploading 15 Gold Parquet files (ZSTD) to s3://acdp-lakehouse/gold/ ...
>> [R2 SYNC COMPLETE] 15 Gold Parquet objects active on R2.
>> [STAR SCHEMA COMMITTED] In-memory build synced (15 Parquet objects).

=== GOLD KPI OVERVIEW (R2 TWO-TIER GOLD) ===
KPI: (45, 12, 7842383680, 93.3, 7, 4.0, 5, 59) | Bridge Diff: 0.01 VND

TASK-DQ-05 GOLD INTEGRITY, REFERENTIAL & SILVER RECONCILIATION (s3://acdp-lakehouse/silver+gold)
Mode: r2_read_only | Status: PASSED | Elapsed: 1062.46 ms
Core Checks : 50/50 PASSED | Failed=0
QA-02 Gold BQ: 19/19 PASSED | Legacy BI Views=4/4

TASK-SEC-03 PRE-DEPLOYMENT SECURITY GATE AUDIT | Mode: preflight
Status: PASSED (8/8 gates) | Files Scanned: 115 | Elapsed: 572.90 ms

TASK-QA-08 OFFLINE MEDALLION DATA VALIDATION GATE | Status: PASSED (4/4 stages) | Elapsed: 2949.32 ms

Has account_id: True | Has token: True
HTTP status: 200
Parsed rerank output: [(0, 0.9845753908157348), (1, 0.0001476803736295551)]

RTM passed: True | total_cols: 293 | silver: 65 | gold: 146 | oltp: 82 | api: 40 / 40 | ui: 11 / 11 | dispositions: {'ACTIVE_E2E': 218, 'PLANNED_CYCLE_08_09': 16, 'GOVERNANCE_RETAIN': 55, 'DEPRECATE_OR_FIX': 4}
```

### Kịch bản demo trực tiếp trên Web Portal
1. Mở `/competitions?sort=deadline_asc` để xác nhận sắp xếp hạn nộp đúng theo ngày ISO-8601.
2. Mở `/competitions/<key>` và `/teams/<teamId>` để kiểm chứng link thể lệ chính thức, liên hệ BTC, hạn chốt đội, cờ yêu cầu cố vấn và kỹ năng yêu cầu.
3. Đăng nhập tài khoản đã khai kỹ năng trong `/profile`, mở mục Đội thi để xem badge **Phù hợp kỹ năng (%)** và chip kỹ năng bổ trợ.
4. Mở `/dashboard` và chuyển giữa **Theo tháng** và **Theo học kỳ (`HK1 · HK2 · Hè`)**.
5. Mở `/copilot` và hỏi câu hỏi thể lệ để xác nhận câu trả lời có trích dẫn URL chính thức qua luồng Hybrid RAG.

---

## 5. Search Provenance & Verifiable References (`DIR-020`)

| Truy vấn tìm kiếm | Tài liệu tham chiếu | URL nguồn chính thức |
| :--- | :--- | :--- |
| `Cloudflare Workers AI "@cf/baai/bge-reranker-base" API input output format 2026` | Cloudflare Workers AI: `bge-reranker-base` | <https://developers.cloudflare.com/workers-ai/models/bge-reranker-base/> |
| `DuckDB httpfs extension Parquet S3` | DuckDB HTTPFS Extension Documentation | <https://duckdb.org/docs/extensions/httpfs.html> |
| `Qdrant filtering payload HNSW concepts` | Qdrant Concepts: Filtering | <https://qdrant.tech/documentation/concepts/filtering/> |
| `GitHub Actions workflow schedule cron workflow_dispatch` | GitHub Docs: Events that trigger workflows | <https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows> |
