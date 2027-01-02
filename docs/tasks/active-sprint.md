# Active Sprint & Context Memory

This document maintains the immediate context, active tasks, and session state for the ACDP project at **Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE)**. **AI agents must review this document at the start of every session and update it upon task completion.**

---

## Current Sprint: Cycle 12 — TLCN Scope Freeze, Audit Fixes & Final Delivery (`DIR-027`)

Theo chỉ thị **DIR-027** (2026-12-19), giai đoạn **TLCN (Phase 1)** đã **đóng băng phát triển tính năng mới** và khóa gọn về đóng gói nghiệm thu. Hiện tại theo [`tasks-data.json`](./tasks-data.json) (`118` tác vụ toàn dự án): **`72/77` tác vụ phạm vi TLCN đã hoàn thành** (`68/73` `TLCN (Phase 1)` + `4/4` `TLCN -> KLTN`), **`1` tác vụ `in_progress`** (`NT-021`), và **`4` tác vụ `todo`** (`TASK-FIN-05`, `TASK-TST-01`, `TASK-DOC-05`, `TASK-DOC-04`); `41` tác vụ `KLTN (Phase 2)` ở trạng thái `todo`. Theo dõi tại [task-registry.md](./task-registry.md) và [tlcn-final-closure-plan.md](./tlcn-final-closure-plan.md).

### Thứ tự thực hiện các tác vụ Cycle 12 & Đóng TLCN

1. **Nhóm Sửa lỗi, Lõi Kỹ thuật Dữ liệu & Đồng bộ Báo cáo đã nộp (Wave 1–2: Đã hoàn thành `TASK-FIN-01..04`, `TASK-FIN-06..07`, `TASK-ACD-01`)**:
   - [x] `TASK-FIN-01` *(Hung & Duy)*: Tinh gọn Pipeline dữ liệu (bỏ heuristic nhảy outbound link lạ ở [`silver_transform.py`](../../src/acdp/v2/silver_transform.py), cập nhật `C02` tại [`data_contracts.py`](../../src/acdp/v2/data_contracts.py), loại `MARKETING ARENA 2026`, sửa trạng thái động cho cả `open`/`upcoming` theo `date.today()` tại [`gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py) và [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py), sửa gộp & phân loại Ban tổ chức) + tích hợp **Delta Lake gọn tại Silver** ([`delta_storage.py`](../../src/acdp/v2/delta_storage.py) bằng `delta-rs` trên R2 `silver/delta/competitions/`: ACID MERGE, Schema Enforcement, Time Travel `history`/`restore`).
   - [x] `TASK-FIN-02` *(Hung)*: Trung lập hóa thương hiệu Web FE (xóa toàn bộ tên trường `HCM-UTE`, `FIT`, `Khoa CNTT` khỏi giao diện `apps/web/`, **giữ nguyên toàn bộ chức năng** Hồ sơ, Ghép đội, Phiếu tổng hợp, Thống kê, Trợ lý, Quản trị), đổi nút link thành `Nguồn tham khảo`, và tinh gọn Trang Thống kê ([`dashboard/page.tsx`](../../apps/web/app/dashboard/page.tsx)) theo giá trị hành động thực tế cho người dùng.
   - [x] `TASK-FIN-03` *(Hung & Duy)*: Sửa Trợ lý Thể lệ RAG (`/copilot`): cài `react-markdown` + `remark-gfm` để render Markdown sạch trên [`CopilotWorkspace.tsx`](../../apps/web/components/copilot/CopilotWorkspace.tsx) và sửa [`rag_service.py`](../../src/acdp/api/services/rag_service.py) tôn trọng `domain_filter`, xóa hardcode `ntu.edu.sg` / `qvic.vn`, cô lập citation theo từng cuộc thi và xóa mã chỉ thị nội bộ khỏi câu trả lời.
   - [x] `TASK-FIN-04` *(Hung & Duy)*: Chạy lại full pipeline dữ liệu thật qua R2 Bronze -> Silver Delta Lake -> Gold Parquets -> Qdrant Cloud (`medallion_pipeline.py`), tạo tập mock data phái sinh (`src/acdp/v2/mock_seed.py`) cho `45` cuộc thi chuẩn hóa (`25` thật + `20` mô phỏng 2027), đồng bộ `488` điểm vector (`45/45` parity).
   - [x] `TASK-FIN-06` *(Hung & Duy)*: Đồng bộ mã nguồn với báo cáo TLCN đã nộp (WS1–WS7): sắp xếp ISO `deadline_asc`, Online Hybrid RAG (BM25 RRF + Cloudflare `@cf/baai/bge-reranker-base`), Skill-Vector Team Matching ([`team_matching.py`](../../src/acdp/api/services/team_matching.py)), bổ sung `8` trường Silver trên trang chi tiết/phiếu đội, mở rộng Discovery (`18` seed, `5` hub, `2` RSS + stdlib `HTMLParser`), lịch học vụ `22–22–4` tuần (`HK1 · HK2 · Hè`), DuckDB SQL ER blocking (`n >= 100`), rebuild 15 Gold Parquets trên R2, và thêm workflow thứ 4 [`pipeline-discovery-refresh.yml`](../../.github/workflows/pipeline-discovery-refresh.yml).
   - [x] `TASK-FIN-07` *(Hung & Duy)*: Hoàn thiện quy tắc Source 1 / Source 2 (`C02_SQL` parity, Facebook post cụ thể làm Source 1, grounding Source 2 trong Source 1, `--follow-source2` 1-hop, truy vấn Discovery `2026 OR 2027`), chạy full pipeline bổ sung không mất dữ liệu (`Bronze 52 HTML`, `Delta v3` `55` dòng, `Gold` `15` Parquets / `10.09 tỷ VND`, `Qdrant` `616` điểm `55/55` parity), audit HTTP trực tiếp 35 nguồn thật và sửa 3 lỗi thực tế: phân trang `/competitions` (`PAGE_SIZE = 24`), nâng `litellm 1.116.0` khôi phục `AdaptiveCrawler`, bổ sung `R2B_RULES_URL_CROSS_MATCH` trong ER và `display_url` giữ `www.` (`olp.vn → https://www.olp.vn/`). Xem [`TASK-FIN-07-supplemental-pipeline-audit-and-fixes.md`](../deliverables/TASK-FIN-07-supplemental-pipeline-audit-and-fixes.md) và [`HTML Dossier`](../deliverables/TASK-FIN-07-supplemental-pipeline-audit-and-fixes-visual-dossier.html).
   - [x] `TASK-FIN-08` *(Hung & Duy)*: Audit toàn diện live site (`24` hạng mục), sửa lỗi UI/UX mobile & logic (Donut `390px` không cắt/tràn ngang, gộp tháng giao kỳ `SeasonalityChart`, `CompetitionCard` 1 dòng + Việt hóa, đồng bộ `BookmarkButton`, xóa lỗi đỏ `401 /auth/refresh`, `?next=`, `not-found.tsx` tiếng Việt, fix contrast `/admin`), redesign Shell (`TopNav` kính mờ + `Ctrl+K` `CommandSearch` + Footer 4 cột), Split Hero 60/40 + Live Spotlight + `FeaturedTabs` + `HomeBentoGrid`, SEO/ISR/CSP (`robots.ts`, `sitemap.ts`, `generateMetadata`, `revalidate=120`), đồng thời bổ sung `include_simulated` ở API/FE và rebuild Silver Delta R2 **`v4`** (`35` thực tế + `20` mô phỏng chuẩn hóa, `22` hết hạn đã về `closed`, SETA thay `502` bằng `ybox.vn` `200 OK`, `Bridge Diff = 0.00 VND`, `34/34 pytest`). Xem [`TASK-FIN-08-portal-audit-redesign-and-r2-remediation.md`](../deliverables/TASK-FIN-08-portal-audit-redesign-and-r2-remediation.md) và [`HTML Dossier`](../deliverables/TASK-FIN-08-portal-audit-redesign-and-r2-remediation-visual-dossier.html).
   - [x] `TASK-ACD-01` *(Hung & Duy)*: Hoàn thiện bộ Slide bảo vệ cuối kỳ (`docs/academic/Slide_BaoVe_TLCN.pptx`, [`Slide_BaoVe_TLCN.html`](../academic/Slide_BaoVe_TLCN.html)) và kịch bản thuyết trình kèm Q&A ([`KichBan_Va_QA_BaoVe_TLCN.md`](../academic/KichBan_Va_QA_BaoVe_TLCN.md)).
2. **Nhóm Sơ đồ `v2/` & Nghiệm thu Production (Còn lại: `TASK-FIN-05`, `TASK-TST-01`)**:
   - `TASK-FIN-05` *(Hung & Duy)*: Giữ nguyên toàn bộ tệp gốc trong [`report-diagrams/`](../../report-diagrams); sao chép và cập nhật bộ sơ đồ Excalidraw đồng bộ với kiến trúc cuối (Delta Lake Silver, Render Free, RAG có Gold Fact lookup, bỏ tên trường/Metabase/MotherDuck) vào `report-diagrams/v2/`.
   - `TASK-TST-01` *(Hung & Duy)*: Kiểm thử E2E trên Production (`https://acdp-platform.vercel.app/`) và diễn tập Demo Day 15 phút (kèm kịch bản Delta Time Travel).
3. **Nhóm Đóng Báo cáo (Còn lại: `TASK-DOC-05`, `TASK-DOC-04`, `NT-021`)**:
   - `TASK-DOC-05` *(Hung & Duy)*: Chụp bộ ảnh Web Production sau khi sửa lưu vào `report-diagrams/v2/ui/` và nhúng vào Chương 5 [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD).
   - `TASK-DOC-04` *(Hung & Duy)*: Đọc đối chiếu Google Doc (`1OOZDBHiyTwpjZOozhGkcbwJueVUh5Fb3`) với [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), tinh gọn toàn văn báo cáo đạt **tối đa <= 100 trang** (bao gồm cả hình), làm rõ lý do từng tầng Kỹ thuật Dữ liệu & định hướng CRUD + HITL ở KLTN, hoàn thiện tiền ngôn FIT-HCMUTE (Mẫu 4–6), trích dẫn IEEE từ [`references.bib`](../academic/references.bib) và Phụ lục.
   - `NT-021` *(Hung & Duy, `in_progress`)*: Kiểm định định dạng, anti-slop, liên kết sống (`0 BROKEN`) và đồng bộ bản cuối lên Google Docs.

---

## Deferred / Moved to KLTN (Phase 2) per `DIR-027`

- **Cycle 11 (`TASK-DLT-01..08`)**: Chuyển phần mở rộng Delta Lake quy mô lớn (RFC/ADR đầy đủ, benchmark 10.000 bản ghi, đối chiếu Iceberg/DuckLake) sang KLTN (xem [RFC-0003](../rfc/RFC-0003-delta-lake-silver-integration.md)); TLCN chỉ dùng bản Delta Lake gọn tại `TASK-FIN-01`.
- **Cycle 09–10 Additions & Deferrals**:
  - `TASK-ING-04`: Nhập 1 URL hoặc danh sách URL tự động trích xuất & kiểm định chất lượng dữ liệu thủ công (Human-in-the-Loop DQ Review) để khắc phục giới hạn pháp lý và chất lượng dữ liệu của crawling diện rộng.
  - `TASK-SRV-07`: Hệ thống CRUD quản lý cuộc thi hoàn chỉnh cho quản trị viên/cộng tác viên.
  - `TASK-DOC-01` (sơ đồ BA/Sequence/FE mở rộng) và `TASK-ACD-02` (nghiên cứu chọn công cụ slide) chuyển sang KLTN; giữ nguyên toàn bộ các đầu việc KLTN đã hoạch định tại Cycle 09–10 (`TASK-SRV-04..06`, `TASK-ING-02`, `TASK-AI-01..02`, `TASK-CLD-09..10`, `TASK-FE-01..02`, `TASK-BE-01`, `TASK-USR-01`, `TASK-OPS-01..04`, `TASK-EVL-01`, `TASK-DOC-02`, `TASK-KLT-01`, `TASK-GLD-03`, `TASK-DQ-11..14`, `TASK-QA-09`, `TASK-QA-15`).

---

## Interactive Task Portal & Reference Ledgers

- **Interactive Task Portal**: Open [`docs/tasks/index.html`](./index.html) in a browser to filter `TLCN` vs `KLTN` cycles, inspect deliverables, or edit tasks directly.
- **Master Task Registry**: [`docs/tasks/task-registry.md`](./task-registry.md) (synced from [`tasks-data.json`](./tasks-data.json) per **DIR-018**).
- **TLCN Closure Plan**: [`docs/tasks/tlcn-final-closure-plan.md`](./tlcn-final-closure-plan.md).
- **Previous Sprint Logs (W1–W13)**: All Cycle 01–08 engineering, specs (`SPEC-0001..0006`), data quality (`TASK-DQ-01..06`), security (`TASK-SEC-01..03`), RAG (`NT-012`, `TASK-QA-07`), CI/CD (`TASK-QA-08`), and Cloud deployment (`TASK-CLD-08`) milestones (`64` tasks) are marked `done` in [`tasks-data.json`](./tasks-data.json).
