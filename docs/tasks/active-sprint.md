# Active Sprint & Context Memory

This document maintains the immediate context, active tasks, and session state for the ACDP project at **Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE)**. **AI agents must review this document at the start of every session and update it upon task completion.**

---

## Current Sprint: Cycle 12 — TLCN Scope Freeze, Audit Fixes & Final Delivery (`DIR-027`)

Theo chỉ thị **DIR-027** (2026-12-19), giai đoạn **TLCN (Phase 1)** đã **đóng băng phát triển tính năng mới** và khóa gọn về **7 đầu việc còn lại** (`67/74` tác vụ TLCN đã hoàn thành). Toàn bộ các hạng mục mở rộng (Delta Lake scale lớn, CRUD, nhập link kiểm định thủ công HITL, sơ đồ bổ sung BA/Sequence/FE) được chuyển sang **KLTN (Phase 2)**. Theo dõi trạng thái tại [task-registry.md](./task-registry.md) và [tlcn-final-closure-plan.md](./tlcn-final-closure-plan.md).

### Thứ tự thực hiện các tác vụ Cycle 12 & Đóng TLCN

1. **Nhóm Sửa lỗi & Lõi Kỹ thuật Dữ liệu (Wave 1 — Đã hoàn thành `TASK-FIN-01..03`)**:
   - [x] `TASK-FIN-01` *(Hung & Duy)*: Tinh gọn Pipeline dữ liệu (bỏ heuristic nhảy outbound link lạ ở [`silver_transform.py`](../../src/acdp/v2/silver_transform.py), cập nhật `C02` tại [`data_contracts.py`](../../src/acdp/v2/data_contracts.py), loại `MARKETING ARENA 2026`, sửa trạng thái động cho cả `open`/`upcoming` theo `date.today()` tại [`gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py) và [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py), sửa gộp & phân loại Ban tổ chức) + tích hợp **Delta Lake gọn tại Silver** ([`delta_storage.py`](../../src/acdp/v2/delta_storage.py) bằng `delta-rs` trên R2 `silver/delta/competitions/`: ACID MERGE, Schema Enforcement, Time Travel `history`/`restore`).
   - [x] `TASK-FIN-02` *(Hung)*: Trung lập hóa thương hiệu Web FE (xóa toàn bộ tên trường `HCM-UTE`, `FIT`, `Khoa CNTT` khỏi giao diện `apps/web/`, **giữ nguyên toàn bộ chức năng** Hồ sơ, Ghép đội, Phiếu tổng hợp, Thống kê, Trợ lý, Quản trị), đổi nút link thành `Nguồn tham khảo`, và tinh gọn Trang Thống kê ([`dashboard/page.tsx`](../../apps/web/app/dashboard/page.tsx)) theo giá trị hành động thực tế cho người dùng.
   - [x] `TASK-FIN-03` *(Hung & Duy)*: Sửa Trợ lý Thể lệ RAG (`/copilot`): cài `react-markdown` + `remark-gfm` để render Markdown sạch trên [`CopilotWorkspace.tsx`](../../apps/web/components/copilot/CopilotWorkspace.tsx) và sửa [`rag_service.py`](../../src/acdp/api/services/rag_service.py) tôn trọng `domain_filter`, xóa hardcode `ntu.edu.sg` / `qvic.vn`, cô lập citation theo từng cuộc thi và xóa mã chỉ thị nội bộ khỏi câu trả lời.
2. **Nhóm Rerun Dữ liệu, Sơ đồ `v2/` & Nghiệm thu Production (Wave 2 — Tiếp theo: `TASK-FIN-04`, `TASK-FIN-05`, `TASK-TST-01`)**:
   - `TASK-FIN-04` *(Hung & Duy)*: Chạy lại full pipeline dữ liệu thật qua R2 Bronze $\rightarrow$ Silver Delta Lake $\rightarrow$ Gold Parquets $\rightarrow$ Qdrant Cloud (`medallion_pipeline.py`), đồng thời tạo tập mock data phái sinh từ dữ liệu thật (`src/acdp/v2/mock_seed.py`) phục vụ demo đầy đủ các trạng thái đang mở/sắp mở.
   - `TASK-FIN-05` *(Hung & Duy)*: Giữ nguyên toàn bộ tệp gốc trong [`report-diagrams/`](../../report-diagrams); sao chép và cập nhật bộ sơ đồ Excalidraw đồng bộ với kiến trúc cuối (Delta Lake Silver, Render Free, RAG có Gold Fact lookup, bỏ tên trường/Metabase/MotherDuck) vào `report-diagrams/v2/`.
   - `TASK-TST-01` *(Hung & Duy)*: Kiểm thử E2E trên Production (`https://acdp-platform.vercel.app/`) và diễn tập Demo Day 15 phút (kèm kịch bản Delta Time Travel).
3. **Nhóm Đóng Báo cáo & Slide Bảo vệ (Wave 3 — `TASK-DOC-05`, `TASK-DOC-04`, `NT-021`, `TASK-ACD-01`)**:
   - `TASK-DOC-05` *(Hung & Duy)*: Chụp bộ ảnh Web Production sau khi sửa lưu vào `report-diagrams/v2/ui/` và nhúng vào Chương 5 [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD).
   - `TASK-DOC-04` *(Hung & Duy)*: Đọc đối chiếu Google Doc (`1OOZDBHiyTwpjZOozhGkcbwJueVUh5Fb3`) với [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), tinh gọn toàn văn báo cáo đạt **tối đa $\le$ 100 trang** (bao gồm cả hình), làm rõ lý do từng tầng Kỹ thuật Dữ liệu & định hướng CRUD + HITL ở KLTN, hoàn thiện tiền ngôn FIT-HCMUTE (Mẫu 4–6), trích dẫn IEEE từ [`references.bib`](../academic/references.bib) và Phụ lục.
   - `NT-021` *(Hung & Duy)*: Kiểm định định dạng, anti-slop, liên kết sống (`0 BROKEN`) và đồng bộ bản cuối lên Google Docs.
   - `TASK-ACD-01` *(Hung & Duy)*: Dựng bộ Slide bảo vệ cuối kỳ tinh gọn (`docs/academic/Slide_BaoVe_TLCN.html`) và bộ Q&A phản biện Hội đồng.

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
