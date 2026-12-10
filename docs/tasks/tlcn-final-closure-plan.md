# Lộ trình hoàn tất Tiểu luận chuyên ngành (TLCN) và bàn giao cuối kỳ

Tài liệu này quy chuẩn hóa lộ trình đóng giai đoạn **TLCN (Phase 1)** từ trạng thái hiện tại (`64/71` tác vụ thuộc hoặc nối sang TLCN đã xong, theo registry ngày 2026-12-10) tới bộ sản phẩm nghiệm thu cuối kỳ hoàn chỉnh. Tệp báo cáo chính thức của giai đoạn TLCN được chốt tại [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD); bản nháp Tuần 10 tại [`BaoCao_TieuLuan_ChuyenNganh_KTDL.md`](../academic/BaoCao_TieuLuan_ChuyenNganh_KTDL.md) được giữ nguyên làm tài liệu lưu trữ lịch sử để không làm gãy các liên kết tham chiếu cũ.

Lộ trình liên kết trực tiếp các đầu việc đang mở (`NT-012`, `NT-021`, `TASK-DOC-01`, `TASK-QA-07`, `TASK-QA-08`, `TASK-TST-01`, `TASK-ACD-01`) với 6 đầu việc mới bổ sung (`TASK-OPS-05`, `TASK-CLD-08`, `TASK-DOC-03`, `TASK-DOC-04`, `TASK-DOC-05`, `TASK-ACD-02`) trong [`tasks-data.json`](./tasks-data.json), [`task-registry.md`](./task-registry.md) và cổng theo dõi [`index.html`](./index.html).

---

## Sơ đồ phụ thuộc 3 trụ cột bàn giao

Toàn bộ phần việc còn lại hội tụ về 3 đầu ra cuối cùng của học phần Tiểu luận chuyên ngành: **Hệ thống Production (Web, API, RAG, CI/CD)**, **Báo cáo chính `FINAL-REPORT.MD`** và **Slide bảo vệ kèm bộ phản biện Hội đồng**.

```mermaid
flowchart LR
    subgraph P1["Trụ cột 1: Production, RAG và Cổng kiểm định"]
        OPS05["TASK-OPS-05<br/>Nâng cấp Prefect v2"] --> CLD08["TASK-CLD-08<br/>Triển khai Full Cloud + Strict Audit"]
        NT012["NT-012<br/>Hoàn tất Ragas từ checkpoint"] --> QA07["TASK-QA-07<br/>Golden QA Set + Gate trích dẫn 100%"]
        QA08["TASK-QA-08<br/>CI Data Validation Gate"] --> CLD08
        QA07 --> TST01["TASK-TST-01<br/>Kiểm thử E2E Cloud & Demo T-15m"]
        CLD08 --> TST01
    end

    subgraph P2["Trụ cột 2: Báo cáo chính FINAL-REPORT.MD"]
        OPS05 --> DOC03["TASK-DOC-03<br/>Sửa 7 lỗi sai lệch P0"]
        DOC01["TASK-DOC-01<br/>Bổ sung sơ đồ BA, Sequence, FE"] --> NT021["NT-021<br/>Đóng bản thảo FINAL-REPORT.MD"]
        DOC04["TASK-DOC-04<br/>Tiền ngôn Mẫu 4-6, BibTeX, Phụ lục"] --> NT021
        CLD08 --> DOC05["TASK-DOC-05<br/>Chụp 9 ảnh UI Production (Ch. 5)"]
        DOC03 --> NT021
        DOC05 --> NT021
        QA07 --> NT021
    end

    subgraph P3["Trụ cột 3: Slide bảo vệ và Phản biện"]
        ACD02["TASK-ACD-02<br/>Nghiên cứu công cụ Slide"] --> ACD01["TASK-ACD-01<br/>Dựng Slide bảo vệ & Bộ Q&A"]
        NT021 --> ACD01
        TST01 --> ACD01
    end
```

---

## Quy trình từng bước triển khai cho phạm vi TLCN

### Giai đoạn A: Khóa lõi kỹ thuật, RAG và cổng kiểm định tự động

1. **Bước 1 (`TASK-OPS-05`): Nâng cấp luồng điều phối Prefect 3 sang nhánh `v2/flow/` *(Đã hoàn thành)***
   Giữ nguyên bản `v1` tại [`src/acdp/flows/medallion_pipeline.py`](../../src/acdp/flows/medallion_pipeline.py) theo `DIR-022`, đồng thời triển khai luồng điều phối `v2` mới tại [`src/acdp/v2/flow/medallion_pipeline.py`](../../src/acdp/v2/flow/medallion_pipeline.py) với 5 tác vụ gọi thẳng `src/acdp/v2/` (`discovery`, `bronze_crawl`/`bronze_validate`, `silver_transform`/`data_contracts`, `gold_star_schema`/`gold_validate`, `rag_ingest`), phát hành `PipelineRunManifest`, hỗ trợ chạy thử ngoại tuyến (`--dry-run --direct` và `--ephemeral`), đồng bộ mục 3.8.1 của [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), và vượt qua `pytest` + `ruff` 100%.

2. **Bước 2 (`NT-012`): Hoàn tất chấm điểm định lượng Ragas từ checkpoint *(Đã hoàn thành)***
   Đã bổ sung cơ chế xoay vòng multi-key Gemini (`GEMINI_API_KEY` + `GEMINI_API_KEY_2..4`) cùng Groq fallback (`RotatingRagasLLM`) và chấm điểm đầy đủ `36/36` bản ghi (`0/144` ô trống) trên tập phân tầng 12 câu hỏi (`--per-category 3`, `top_k=4`, `warmup=2`). Đã xuất kết quả vào [`0001-results.json`](../experiments/data/0001-results.json), [`0001-system-c-scorecard.json`](../experiments/data/0001-system-c-scorecard.json), cập nhật [`0001-rag-baseline-evaluation.md`](../experiments/0001-rag-baseline-evaluation.md), [`NT-012-dual-layer-rag-and-ragas-harness.md`](../deliverables/NT-012-dual-layer-rag-and-ragas-harness.md) và [`NT-012-dual-layer-rag-and-ragas-harness-visual-dossier.html`](../deliverables/NT-012-dual-layer-rag-and-ragas-harness-visual-dossier.html).

3. **Bước 3 (`TASK-QA-07`): Chuẩn hóa Golden QA Set theo Persona và ngưỡng chống bịa đặt** (`done` — 2026-12-06)
   Mở rộng bộ câu hỏi đánh giá bám sát các kịch bản của 4 nhóm người dùng (`P1`–`P4`) và yêu cầu thẩm định từ Giảng viên hướng dẫn, bổ sung tập câu hỏi ngoài phạm vi (`negative queries`) để kiểm chứng tỷ lệ trích dẫn URL chính thức đạt `100%` theo quy tắc không suy diễn của hệ thống. Đầu ra lưu tại [`docs/deliverables/TASK-QA-07-rag-golden-qa-and-citation-gate.md`](../deliverables/TASK-QA-07-rag-golden-qa-and-citation-gate.md) và [`docs/deliverables/TASK-QA-07-rag-golden-qa-and-citation-gate-visual-dossier.html`](../deliverables/TASK-QA-07-rag-golden-qa-and-citation-gate-visual-dossier.html) làm căn cứ số liệu chính thức cho Bảng 4.9 trong báo cáo.

4. **Bước 4 (`TASK-QA-08`): Thiết lập CI/CD Data Validation Gate tách biệt với lịch giữ sống**
   Giữ nguyên [`keep-alive.yml`](../../.github/workflows/keep-alive.yml) cho tác vụ ping dịch vụ hàng ngày và sao lưu `pg_dump` Chủ nhật. Tạo mới `.github/workflows/ci-validation.yml` chạy trên mỗi lần đẩy mã hoặc yêu cầu hợp nhất với 3 nhánh kiểm tra hoàn toàn ngoại tuyến: kiểm tra tĩnh và kiểm thử API (`ruff`, `pytest`), cổng chất lượng dữ liệu (Bronze provenance, Silver ODCS, Gold DuckDB trên fixture), và kiểm tra kiểu cùng biên dịch giao diện Next.js 16 (`tsc --noEmit`, `npm run build`). Tài liệu bàn giao lưu tại `docs/deliverables/TASK-QA-08-ci-pipeline-and-dq-tests.md`.

### Giai đoạn B: Triển khai Production Web/Cloud và kiểm thử E2E

5. **Bước 5 (`TASK-CLD-08`): Triển khai Production Full Cloud (`$0/tháng`) và chạy Security Strict Gate *(Đã hoàn thành)***
   Đã triển khai đồng bộ toàn bộ stack lên hạ tầng Cloud miễn phí: Next.js 16 trên Vercel Hobby (`https://acdp-platform.vercel.app`), FastAPI Docker trên Render Free (`https://acdp-api.onrender.com`), PostgreSQL 18 trên Supabase (Supavisor Pooler IPv4 cổng `6543`), Qdrant Cloud (`acdp_competitions_bge_m3`) và Cloudflare R2 (`15` Gold Parquets). Triển khai trình nghiệm thu tự động [`prod_verify.py`](../../src/acdp/v2/prod_verify.py), xác nhận `/api/v1/health` trả `200 OK` (`24` cuộc thi), Same-Origin `rewrites()` qua Vercel hoạt động ổn định và cổng kiểm toán [`security_audit.py`](../../src/acdp/v2/security_audit.py) `--strict-prod` đạt `8/8 PASS` (`EXIT 0`), ghi nhận tại [`TASK-CLD-08-production-cloud-deployment-verification.md`](../deliverables/TASK-CLD-08-production-cloud-deployment-verification.md).

6. **Bước 6 (`TASK-TST-01`): Kiểm thử E2E trên URL công khai và diễn tập Demo Day (T-15 phút)**
   Thực hiện kiểm thử tích hợp đầu cuối toàn bộ luồng nghiệp vụ trên môi trường Production vừa nghiệm thu: đăng nhập, tìm kiếm và lọc cuộc thi, tải hồ sơ Mini-CV kèm tệp PDF lên R2, tạo nhóm và duyệt thành viên khóa hàng PostgreSQL, xuất trang tóm tắt A4 cho giảng viên (`/teams/[teamId]`), hỏi đáp thể lệ có trích dẫn nguồn trên `/copilot` và kiểm tra trang quản trị `/admin`. Hoàn thiện bảng kiểm chuẩn bị trước giờ bảo vệ 15 phút (`pre-warm` đánh thức container miễn phí) và phương án dự phòng Docker cục bộ ngoại tuyến trong `tests/api/`.

### Giai đoạn C: Hoàn thiện báo cáo chính `FINAL-REPORT.MD` và hệ thống sơ đồ

7. **Bước 7 (`TASK-DOC-03`): Sửa dứt điểm 7 lỗi sai lệch P0 trong `FINAL-REPORT.MD` *(Đã hoàn thành 2026-12-10)***
   Đã sửa sáu nhóm sai lệch văn bản và xác nhận mục Prefect v2 vốn đã đúng. Bằng chứng từng mục và kết quả kiểm chứng nằm tại [`TASK-DOC-03-report-consistency.md`](../deliverables/TASK-DOC-03-report-consistency.md). Bảng 1 giữ các giá trị trước sửa để truy vết nguyên nhân.

###### Bảng 1: Danh mục 7 lỗi sai lệch P0 cần hiệu chỉnh trong FINAL-REPORT.MD

| STT | Vị trí hiện tại | Nội dung sai lệch | Giá trị chuẩn cần sửa theo mã nguồn |
| :-: | :--- | :--- | :--- |
| 1 | Chương 3 (dòng 1071) | Ghi 9 bảng lõi Gold gồm 6 chiều, 2 sự kiện, 1 cầu | Sửa thành 4 bảng chiều, 3 bảng sự kiện, 2 bảng cầu cho khớp Chương 2 và Gold script |
| 2 | Chương 2 (dòng 355, 595) | Ghi 26 User Stories, 30 API endpoints, 266 cột | Đồng bộ theo [`qa02-rtm-audit-report.json`](../experiments/data/qa02-rtm-audit-report.json): 27 User Stories, 40 FastAPI routes (37 public trong `openapi.json`), 293 cột |
| 3 | Bảng 3.4 (dòng 816) | Ghi tên bảng PostgreSQL là `bookmarks`, `team_workspaces` | Sửa đúng tên bảng trong [`models.py`](../../src/acdp/api/db/models.py): `saved_competitions`, `competition_teams` |
| 4 | Bảng 3.3 (dòng 786–788) | Ghi sai 3 đường dẫn `odcs_silver_competitions_v3.yaml`, `apps/web/app/(portal)/`, `tests/v2/` | Sửa thành [`acdp-silver-competition.odcs.yaml`](../contracts/acdp-silver-competition.odcs.yaml), `apps/web/app/` và `tests/` |
| 5 | Chương 3 (dòng 1346) | Ghi nhánh sao lưu trên R2 là `backups/postgres/` | Sửa thành `backups/oltp/` cho khớp dòng 619 và [`keep-alive.yml`](../../.github/workflows/keep-alive.yml) |
| 6 | Chương 3 (dòng 1121–1124) | Văn bản ghi `read_only=True` nhưng đoạn mã ghi `read_only=False` | Diễn giải rõ phiên DuckDB `:memory:` chỉ dùng để đọc `SELECT` tệp Parquet trên R2 |
| 7 | Chương 2–3 (dòng 605, 1315–1325) | Mô tả Prefect v2 nhưng đoạn mã vẫn gọi mô-đun v1 | Đã đồng bộ sang [`src/acdp/v2/flow/medallion_pipeline.py`](../../src/acdp/v2/flow/medallion_pipeline.py) trong `TASK-OPS-05` (giữ nguyên bản v1 tại `src/acdp/flows/`) |

8. **Bước 8 (`TASK-DOC-01`): Hoàn thiện 5 nhóm sơ đồ kỹ thuật và dọn ảnh thừa**
   Kho [`report-diagrams`](../../report-diagrams) đã có sẵn nhóm Data/AI Pipeline, Cloud Deployment, Gold Star ERD, OLTP ERD và Orchestration. Cần vẽ bổ sung 3 nhóm sơ đồ còn thiếu để đủ chuẩn 5 góc nhìn: nhóm BA (Use Case tổng quát và Activity/BPMN luồng ghép đội, thẩm định giảng viên), nhóm UML Sequence (đăng nhập JWT, tạo/duyệt đội `SELECT ... FOR UPDATE`, hỏi đáp Dual-Layer RAG), và nhóm Frontend (Sitemap 11 tuyến giao diện và luồng kiểu tĩnh OpenAPI TypeScript). Đồng thời xóa tệp ảnh cũ không sử dụng [`acdp-pipeline.png`](../../report-diagrams/acdp-pipeline.png), nhúng toàn bộ sơ đồ mới vào [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) và ghi nhận tại `docs/deliverables/TASK-DOC-01-tlcn-complete-diagrams-and-report-polish.md`.

9. **Bước 9 (`TASK-DOC-04`): Tích hợp tiền ngôn FIT-HCMUTE, tài liệu khoa học và Phụ lục**
   Chuyển khung tiền ngôn chuẩn từ [`BaoCao_TieuLuan_ChuyenNganh_KTDL.md`](../academic/BaoCao_TieuLuan_ChuyenNganh_KTDL.md) sang phần đầu của [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) gồm: Bìa chính, Bìa phụ, Phiếu nhận xét GVHD và GVPB (`Mẫu 6`), Lời cảm ơn, Đề cương chi tiết (`Mẫu 4`), Danh mục bảng biểu, Danh mục hình vẽ và `Abstract` tiếng Anh. Bổ sung các bài báo khoa học cốt lõi (RAG, Ragas, Lakehouse) từ [`references.bib`](../academic/references.bib) vào mục Tài liệu tham khảo theo chuẩn IEEE, và viết đầy đủ mục `PHỤ LỤC` (cấu trúc mã nguồn bàn giao, danh sách biến môi trường, hướng dẫn vận hành).

10. **Bước 10 (`TASK-DOC-05`): Chụp và nhúng 9 ảnh giao diện Web Production vào Chương 5**
    Sau khi hoàn tất `TASK-CLD-08`, truy cập môi trường Production để chụp đủ 9 ảnh màn hình rõ nét theo đúng danh mục Bảng 5.1 (`Hình 5.1` đến `Hình 5.9`, bao gồm cả chế độ xem trước bản in A4 tại `/teams/[teamId]`), lưu vào thư mục `report-diagrams/ui/` và thay thế toàn bộ 9 khung giữ chỗ trong Chương 5 của [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD).

11. **Bước 11 (`NT-021`): Cập nhật số liệu Ragas và kiểm định xuất bản báo cáo cuối**
    Điền bảng điểm Ragas thực đo từ `NT-012` và `TASK-QA-07` vào Bảng 4.9 của [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD). Chạy đầy đủ bộ kiểm tra tự động gồm [`check_thesis_formatting.py`](../../.agents/skills/thesis-writer/scripts/check_thesis_formatting.py), [`detect_ai_slop.py`](../../.agents/skills/anti-slop-scientific-writer/scripts/detect_ai_slop.py) chế độ `--strict` và kiểm tra liên kết sống [`verify_links.py`](../../.agents/skills/url-link-verifier/scripts/verify_links.py) trước khi xuất bản Google Docs và PDF nộp Giảng viên hướng dẫn.

### Giai đoạn D: Nghiên cứu công cụ Slide, dựng Slide bảo vệ và chuẩn bị phản biện

12. **Bước 12 (`TASK-ACD-02`): Nghiên cứu và chốt công cụ dựng Slide bảo vệ**
    Trước khi soạn toàn bộ bài trình chiếu, thực hiện đánh giá thực nghiệm trên 2 slide mẫu để chọn công cụ phù hợp nhất giữa 5 phương án theo Bảng 2.

###### Bảng 2: Ma trận tiêu chí đánh giá 5 phương án công cụ dựng Slide bảo vệ TLCN

| Phương án công cụ | An toàn ngoại tuyến tại hội trường | Quản lý phiên bản Git và tái sử dụng ảnh | Thẩm mỹ và hiển thị tiếng Việt | Xuất tệp nộp khoa (`.pdf` / `.pptx`) | Ghi chú áp dụng |
| :--- | :--- | :--- | :--- | :--- | :--- |
| HTML5/CSS độc lập (self-contained) | Rất cao (chạy cục bộ không cần mạng) | Tuyệt đối (văn bản thuần, nhúng thẳng `report-diagrams/`) | Tốt nếu nhúng font hệ thống hoặc font cục bộ | Xuất PDF qua in trình duyệt; không xuất trực tiếp `.pptx` | Phù hợp khi tự trình chiếu bằng laptop cá nhân |
| Marp (Markdown + CSS) | Cao (xuất sẵn HTML/PDF/PPTX) | Tuyệt đối (Markdown thuần, dễ rà soát thay đổi) | Tốt, nhất quán bố cục kỹ thuật | Xuất trực tiếp cả HTML, PDF và `.pptx` | Tối ưu cho quy trình viết slide từ tài liệu kỹ thuật |
| Reveal.js (HTML/JS) | Cao (khi đóng gói tài nguyên nội bộ) | Tuyệt đối | Tốt, hỗ trợ hiệu ứng xuất hiện từng bước | Xuất PDF qua tham số `?print-pdf` | Hữu ích khi cần chuyển động minh họa từng lớp |
| Canva (qua MCP hoặc giao diện web) | Thấp nếu trình chiếu trực tiếp; cần xuất PDF dự phòng | Không hỗ trợ diff bằng Git | Rất cao nhờ thư viện bố cục sẵn | Xuất PDF ổn định; xuất `.pptx` đôi khi lệch chữ tiếng Việt | Chỉ nên dùng khi chốt xong toàn bộ nội dung văn bản và số liệu |
| PowerPoint / Google Slides (qua MCP) | Cao với tệp `.pptx` cục bộ | Kém (tệp nhị phân hoặc lưu đám mây) | Phụ thuộc template; sinh tự động qua MCP dễ tràn khung chữ | Định dạng `.pptx` chuẩn máy tính hội trường | Nên dùng làm bước chỉnh sửa hậu kỳ hoặc bản dự phòng |

    Kết quả của `TASK-ACD-02` được ghi nhận tại `docs/deliverables/TASK-ACD-02-defense-slide-tooling-evaluation.md` nhằm chốt một phương án chính thức và một phương án dự phòng cho bước tiếp theo.

13. **Bước 13 (`TASK-ACD-01`): Dựng bộ Slide bảo vệ cuối kỳ và ngân hàng câu hỏi phản biện**
    Dựa trên công cụ đã chọn ở Bước 12 cùng số liệu chuẩn hóa từ [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) và kết quả E2E ở Bước 6, xây dựng bộ slide 12–15 trang đáp ứng khung thời gian bảo vệ FIT-HCMUTE (15–20 phút trình bày, 5 phút demo thực tế, 10 phút hỏi đáp) và trả lời trọn vẹn 3 câu hỏi cốt lõi (*"Làm gì? Làm như thế nào? Kết quả ra sao?"*). Đồng thời lập kịch bản phân công thuyết trình giữa Hưng và Duy cùng ngân hàng câu hỏi phản biện Hội đồng (trích xuất trực tiếp số liệu từ `TASK-QA-01..03`, `TASK-DQ-01..06`, `TASK-SEC-03`, `NT-012`), xuất bản tệp chính tại `docs/academic/Slide_BaoVe_TLCN.html` (hoặc định dạng xuất kèm theo quyết định của `TASK-ACD-02`).

---

## Bảng tổng hợp toàn bộ 13 đầu việc đóng giai đoạn TLCN

| Thứ tự | Mã Task | Trụ cột | Trạng thái | Phụ thuộc chính | Đầu ra mục tiêu |
| :-: | :--- | :--- | :---: | :--- | :--- |
| 1 | `TASK-OPS-05` | Production | `done` | Không | [`medallion_pipeline.py`](../../src/acdp/v2/flow/medallion_pipeline.py) |
| 2 | `NT-012` | Production | `done` | Không | [`0001-rag-baseline-evaluation.md`](../experiments/0001-rag-baseline-evaluation.md) |
| 3 | `TASK-QA-07` | Production | `done` | `NT-012` | `docs/deliverables/TASK-QA-07-rag-golden-qa-and-citation-gate.md` + `TASK-QA-07-rag-golden-qa-and-citation-gate-visual-dossier.html` |
| 4 | `TASK-QA-08` | Production | `done` | Không | `.github/workflows/ci-validation.yml`, `docs/deliverables/TASK-QA-08-ci-pipeline-and-dq-tests.md` |
| 5 | `TASK-CLD-08` | Production | `done` | `TASK-OPS-05`, `TASK-QA-08` | [`TASK-CLD-08-production-cloud-deployment-verification.md`](../deliverables/TASK-CLD-08-production-cloud-deployment-verification.md) |
| 6 | `TASK-TST-01` | Production | `todo` | `TASK-CLD-08`, `TASK-QA-07` | `tests/api` |
| 7 | `TASK-DOC-03` | Docs | `done` | `TASK-OPS-05` | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), [`TASK-DOC-03-report-consistency.md`](../deliverables/TASK-DOC-03-report-consistency.md) |
| 8 | `TASK-DOC-01` | Docs | `todo` | Không | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), [`report-diagrams`](../../report-diagrams) |
| 9 | `TASK-DOC-04` | Docs | `todo` | Không | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), [`references.bib`](../academic/references.bib) |
| 10 | `TASK-DOC-05` | Docs | `todo` | `TASK-CLD-08` | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD), `report-diagrams/ui/` |
| 11 | `NT-021` | Docs | `in_progress` | `TASK-DOC-01`, `03`, `04`, `05`, `TASK-QA-07` | [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD) |
| 12 | `TASK-ACD-02` | Slides | `todo` | Không | `docs/deliverables/TASK-ACD-02-defense-slide-tooling-evaluation.md` |
| 13 | `TASK-ACD-01` | Slides | `todo` | `TASK-ACD-02`, `NT-021`, `TASK-TST-01` | `docs/academic/Slide_BaoVe_TLCN.html` |
