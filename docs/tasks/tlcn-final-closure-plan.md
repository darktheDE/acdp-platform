# Lộ trình hoàn tất Tiểu luận chuyên ngành (TLCN) sau Đóng băng Phạm vi (`DIR-027`)

Tài liệu này cập nhật lộ trình đóng giai đoạn **TLCN (Phase 1)** theo chỉ thị **DIR-027** (2026-12-19): ngưng phát triển tính năng mới, tập trung kiểm toán và sửa dứt điểm các lỗi trải nghiệm/dữ liệu cốt lõi, bổ sung **Delta Lake gọn tại Silver**, bảo tồn bộ sơ đồ gốc trong [`report-diagrams/`](../../report-diagrams) (chỉnh sửa trong `report-diagrams/v2/`), tinh gọn báo cáo chính [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) về **tối đa $\le$ 100 trang** (bao gồm cả hình) và đồng bộ với Google Doc (`1OOZDBHiyTwpjZOozhGkcbwJueVUh5Fb3`).

Hiện có **`72/77`** tác vụ thuộc phạm vi TLCN đã hoàn thành (`68/73` `TLCN (Phase 1)` + `4/4` `TLCN -> KLTN`); **`1`** tác vụ đang xử lý (`NT-021`, `in_progress`) và **`4`** tác vụ còn lại (`todo`: `TASK-FIN-05`, `TASK-TST-01`, `TASK-DOC-05`, `TASK-DOC-04`). Tổng toàn dự án: `118` tác vụ (`72` `done`, `1` `in_progress`, `45` `todo`, trong đó `41` thuộc `KLTN (Phase 2)`).

---

## Sơ đồ phụ thuộc 3 làn hoàn thiện TLCN

```mermaid
flowchart LR
    subgraph W1["Làn 1: Sửa lỗi lõi & Delta Silver (Code)"]
        FIN01["TASK-FIN-01<br/>Pipeline URL, Status động, BTC<br/>& Delta Lake gọn tại Silver"]
        FIN02["TASK-FIN-02<br/>FE trung lập (giữ đủ chức năng)<br/>& Tinh gọn Dashboard"]
        FIN03["TASK-FIN-03<br/>RAG Render Markdown<br/>& Sửa ref sai nguồn"]
    end

    subgraph W2["Làn 2: Rerun, Sơ đồ v2 & E2E"]
        FIN01 --> FIN04["TASK-FIN-04 (done)<br/>Chạy lại Full Pipeline<br/>+ Mock Data phái sinh"]
        FIN02 --> FIN04
        FIN03 --> FIN04
        FIN04 --> FIN06["TASK-FIN-06 (done)<br/>Đồng bộ Code theo Thesis<br/>(WS1-WS7 & Gold R2)"]
        FIN06 --> FIN07["TASK-FIN-07 (done)<br/>Bổ sung Source 1/2 &<br/>Silver Delta v3 (55 dòng)"]
        FIN07 --> FIN08["TASK-FIN-08 (done)<br/>Audit/Redesign, Delta v4,<br/>RAG Fix & Qdrant 55/55"]
        FIN01 --> FIN05["TASK-FIN-05 (todo)<br/>Cập nhật Sơ đồ Excalidraw<br/>vào report-diagrams/v2/"]
        FIN08 --> TST01["TASK-TST-01 (todo)<br/>Kiểm thử E2E Production<br/>& Demo Day 15 phút"]
    end

    subgraph W3["Làn 3: Báo cáo (<= 100 trang) & Slide"]
        FIN08 --> DOC05["TASK-DOC-05 (todo)<br/>Chụp ảnh Web mới<br/>vào report-diagrams/v2/ui/"]
        FIN05 --> DOC04["TASK-DOC-04 (todo)<br/>Đối chiếu Google Docs, Tinh gọn<br/>Tiền ngôn, BibTeX & Phụ lục"]
        DOC04 --> NT021["NT-021 (in_progress)<br/>Khép kín FINAL-REPORT.MD<br/>& Đồng bộ Google Docs"]
        DOC05 --> NT021
        NT021 --> ACD01["TASK-ACD-01 (done)<br/>Slide Bảo vệ TLCN<br/>& Bộ Q&A Phản biện"]
        TST01 --> ACD01
    end
```

---

## Danh mục 13 tác vụ Cycle 12 & Đóng TLCN (`8` đã xong, `1` đang làm, `4` còn lại)

| Thứ tự | Mã Task | Trạng thái | Phụ trách | Phạm vi thực hiện chính | Đầu ra mục tiêu |
| :-: | :--- | :---: | :---: | :--- | :--- |
| 1 | **`TASK-FIN-01`** | `done` | Hung & Duy | Bỏ heuristic đoán outbound link lạ trong [`silver_transform.py`](../../src/acdp/v2/silver_transform.py) để URL khớp đúng nguồn đã cào; loại `MARKETING ARENA 2026`; sửa trạng thái động cho cả `open`/`upcoming` theo `date.today()` tại [`gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py) và [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py); gộp tên & sửa tier Ban tổ chức; triển khai **Delta Lake gọn tại Silver** ([`delta_storage.py`](../../src/acdp/v2/delta_storage.py) bằng `delta-rs` trên R2: ACID MERGE, Schema Enforcement, Time Travel `history`/`restore`). | [`silver_transform.py`](../../src/acdp/v2/silver_transform.py), [`delta_storage.py`](../../src/acdp/v2/delta_storage.py), [`gold_star_schema.py`](../../src/acdp/v2/gold_star_schema.py), [`gold_queries.py`](../../src/acdp/api/services/gold_queries.py) |
| 2 | **`TASK-FIN-02`** | `done` | Hung | Xóa tên trường `HCM-UTE`, `FIT`, `Khoa CNTT` khỏi giao diện `apps/web/` để sản phẩm trung lập (giữ nguyên toàn bộ chức năng Hồ sơ, Ghép đội, Phiếu tổng hợp, Thống kê, Trợ lý, Quản trị); đổi nút link thành `Nguồn tham khảo`; tinh gọn `/dashboard` để 4 KPI và biểu đồ mang lại giá trị hành động rõ ràng. | [`apps/web`](../../apps/web/app/dashboard/page.tsx), [`CompetitionCard.tsx`](../../apps/web/components/competitions/CompetitionCard.tsx) |
| 3 | **`TASK-FIN-03`** | `done` | Hung & Duy | Cài `react-markdown` + `remark-gfm` vào [`CopilotWorkspace.tsx`](../../apps/web/components/copilot/CopilotWorkspace.tsx); sửa [`rag_service.py`](../../src/acdp/api/services/rag_service.py) tôn trọng tuyệt đối `domain_filter` ở nhánh Gold Fact, bỏ hardcode `ntu.edu.sg` / `qvic.vn`, cô lập citation theo từng cuộc thi và xóa mã chỉ thị nội bộ khỏi câu trả lời. | [`CopilotWorkspace.tsx`](../../apps/web/components/copilot/CopilotWorkspace.tsx), [`rag_service.py`](../../src/acdp/api/services/rag_service.py) |
| 4 | **`TASK-FIN-04`** | `done` | Hung & Duy | Chạy lại full pipeline dữ liệu thật (Bronze -> Silver Delta Lake -> 15 Gold Parquets -> Qdrant Cloud) kèm bộ mock data phái sinh từ dữ liệu thật (`src/acdp/v2/mock_seed.py`) phục vụ demo đầy đủ trạng thái Đang mở/Sắp mở. | [`medallion_pipeline.py`](../../src/acdp/v2/flow/medallion_pipeline.py), [`mock_seed.py`](../../src/acdp/v2/mock_seed.py), [`TASK-FIN-04`](../deliverables/TASK-FIN-04-pipeline-rerun-and-mock-dataset.md) |
| 5 | **`TASK-FIN-06`** | `done` | Hung & Duy | Đồng bộ mã nguồn với báo cáo TLCN đã nộp (WS1–WS7): ISO `deadline_asc`, Hybrid RAG BM25 RRF + `@cf/baai/bge-reranker-base`, Skill-Vector Team Matching, `8` trường Silver trên trang chi tiết/phiếu đội, Discovery `18` seed/`5` hub/`2` RSS + stdlib `HTMLParser`, lịch học vụ `22–22–4` tuần (`HK1 · HK2 · Hè`), DuckDB SQL ER blocking (`n >= 100`), rebuild 15 Gold Parquets R2 và workflow [`pipeline-discovery-refresh.yml`](../../.github/workflows/pipeline-discovery-refresh.yml). | [`team_matching.py`](../../src/acdp/api/services/team_matching.py), [`rag_service.py`](../../src/acdp/api/services/rag_service.py), [`TASK-FIN-06`](../deliverables/TASK-FIN-06-thesis-code-alignment.md) |
| 6 | **`TASK-FIN-07`** | `done` | Hung & Duy | Hoàn thiện quy tắc Source 1/2 (`C02_SQL` parity, `--follow-source2` 1-hop, `2026 OR 2027`), bổ sung Delta v3 (`55` dòng), phân trang `/competitions` (`PAGE_SIZE = 24`), nâng `litellm 1.116.0`, thêm `R2B_RULES_URL_CROSS_MATCH` và `display_url` giữ `www.`. | [`TASK-FIN-07`](../deliverables/TASK-FIN-07-supplemental-pipeline-audit-and-fixes.md), [`HTML Dossier`](../deliverables/TASK-FIN-07-supplemental-pipeline-audit-and-fixes-visual-dossier.html) |
| 7 | **`TASK-FIN-08`** | `done` | Hung & Duy | Audit toàn diện live site (`24` hạng mục), sửa UI/UX mobile & dark mode, redesign Shell (`TopNav` + `Ctrl+K` + Footer 4 cột), Split Hero/Bento, SEO/ISR/CSP, thêm `include_simulated`, rebuild Silver Delta R2 `v4` (`Bridge Diff = 0.00 VND`), sửa RAG Copilot false abstention + reset `domainFilter`, đồng bộ Qdrant Cloud `55/55` (`480` pts, `0` orphans), `36/36 pytest`. | [`rag_service.py`](../../src/acdp/api/services/rag_service.py), [`CopilotWorkspace.tsx`](../../apps/web/components/copilot/CopilotWorkspace.tsx), [`TASK-FIN-08`](../deliverables/TASK-FIN-08-portal-audit-redesign-and-r2-remediation.md) |
| 8 | **`TASK-ACD-01`** | `done` | Hung & Duy | Xây dựng bộ Slide bảo vệ cuối kỳ (16 slide HTML + PPTX) và kịch bản thuyết trình kèm ngân hàng Q&A phản biện Hội đồng. | [`Slide_BaoVe_TLCN.html`](../academic/Slide_BaoVe_TLCN.html), [`KichBan_Va_QA_BaoVe_TLCN.md`](../academic/KichBan_Va_QA_BaoVe_TLCN.md) |
| 9 | **`TASK-FIN-05`** | `todo` | Hung & Duy | Giữ nguyên bản cũ trong [`report-diagrams/`](../../report-diagrams); tạo `report-diagrams/v2/`, sao chép và cập nhật các sơ đồ `.excalidraw` + `.png` khớp kiến trúc cuối (Delta Lake Silver, Render Free, Gold Fact lookup trong RAG, bỏ tên trường/Metabase/MotherDuck). | `report-diagrams/v2`, [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) |
| 10 | **`TASK-TST-01`** | `todo` | Hung & Duy | Kiểm thử E2E toàn luồng trên Production (`https://acdp-platform.vercel.app/`) sau rerun và diễn tập Demo Day 15 phút (bao gồm kịch bản Delta Lake Time Travel `history`/`restore`). | [`tests/api`](../../tests/api) |
| 11 | **`TASK-DOC-05`** | `todo` | Hung & Duy | Chụp bộ ảnh Web Production sau khi sửa lưu vào `report-diagrams/v2/ui/` và thay thế các placeholder ở Chương 5 [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD). | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), `report-diagrams/v2/ui` |
| 12 | **`TASK-DOC-04`** | `todo` | Hung & Duy | Đọc và đối chiếu Google Doc (`1OOZDBHiyTwpjZOozhGkcbwJueVUh5Fb3`) với [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD); tinh gọn văn bản về **<= 100 trang** (bao gồm cả hình); làm rõ lý do từng tầng Kỹ thuật Dữ liệu & định hướng CRUD/HITL ở KLTN; hoàn thiện tiền ngôn Mẫu 4–6, trích dẫn từ [`references.bib`](../academic/references.bib) và Phụ lục. | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), [`references.bib`](../academic/references.bib) |
| 13 | **`NT-021`** | `in_progress` | Hung & Duy | Kiểm định định dạng, anti-slop (`--strict`), liên kết (`0 BROKEN`) và đồng bộ bản thảo cuối lên Google Docs. | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) |

---

## Các đầu việc đã hoàn tất thuộc nhóm đóng TLCN trước đó

- `TASK-OPS-05` (`done`): Nâng cấp Prefect 3 Flow sang [`src/acdp/v2/flow/medallion_pipeline.py`](../../src/acdp/v2/flow/medallion_pipeline.py).
- `NT-012` (`done`) & `TASK-QA-07` (`done`): Hoàn tất thực nghiệm Ragas (`36/36` bản ghi) và Golden QA Set trích dẫn nguồn.
- `TASK-QA-08` (`done`): Thiết lập CI/CD Data Validation Gate tại [`.github/workflows/ci-validation.yml`](../../.github/workflows/ci-validation.yml).
- `TASK-CLD-08` (`done`): Triển khai & nghiệm thu hạ tầng Full Cloud (`https://acdp-platform.vercel.app/` & `https://acdp-api.onrender.com`).
- `TASK-DOC-03` (`done`): Rà soát và sửa 7 lỗi sai lệch P0 trong [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD).

---

## Các hạng mục chuyển sang Khóa luận Tốt nghiệp (KLTN — Phase 2)

Theo **DIR-027**, toàn bộ các đầu việc mở rộng không nằm trong 10 tác vụ TLCN ở trên được chuyển sang **KLTN (`Cycle 09–11`)**:

1. **Giải pháp thay thế/bổ trợ Web Crawling do giới hạn pháp lý & chất lượng dữ liệu (mới)**:
   - **`TASK-ING-04`**: Nhập 1 URL hoặc danh sách URL cuộc thi $\rightarrow$ tự động trích xuất bản nháp $\rightarrow$ kiểm định chất lượng dữ liệu thủ công (Human-in-the-Loop DQ Review) trước khi duyệt xuất bản vào Lakehouse & Vector DB.
   - **`TASK-SRV-07`**: Hệ thống CRUD quản lý cuộc thi hoàn chỉnh (Tạo/Sửa/Ẩn) trên cổng Quản trị, đồng bộ phiên bản qua Silver Delta Lake.
2. **Mở rộng quy mô & Tối ưu Production (`Cycle 09–11`)**:
   - **`TASK-DLT-01..08`** (`Cycle 11`): Nghiên cứu RFC/ADR đầy đủ, benchmark 100–10.000 bản ghi, đánh giá Iceberg/DuckLake.
   - **`TASK-DOC-01`** & **`TASK-ACD-02`**: Bộ sơ đồ mở rộng BA/Sequence/FE và đánh giá công cụ slide.
   - **`TASK-SRV-04..06`**, **`TASK-ING-02`**, **`TASK-AI-01..02`**, **`TASK-CLD-09..10`**, **`TASK-FE-01..02`**, **`TASK-BE-01`**, **`TASK-USR-01`**, **`TASK-OPS-01..04`**, **`TASK-EVL-01`**, **`TASK-GLD-03`**, **`TASK-DQ-11..14`**, **`TASK-QA-09`**, **`TASK-QA-15`**, **`TASK-DOC-02`**, **`TASK-KLT-01`**: Giữ nguyên lộ trình KLTN trong [`tasks-data.json`](./tasks-data.json).
