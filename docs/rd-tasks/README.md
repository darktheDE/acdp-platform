# ACDP R&D Tasks Hub: Nghiên Cứu & Định Hình Giải Pháp Kỹ Thuật

> **Phụ trách chính (Initiator / Author)**: Nguyễn Văn Quang Duy (@QuangDuyReal)  
> **Đồng phụ trách & Kỹ thuật (Co-author & Tech Lead)**: Đỗ Kiến Hưng (@darktheDE)  
> **Cán bộ hướng dẫn khoa học**: ThS. Trần Quang Khải  
> **Đơn vị**: Khoa Công nghệ Thông tin - Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE)  
> **Chuyên ngành**: Kỹ thuật Dữ liệu (Data Engineering)

---

## 1. Giới Thiệu & Mục Đích Của Thư Mục `docs/rd-tasks/`

Trong giai đoạn đầu (R&D Phase) của đề tài **Tiểu luận chuyên ngành (TLCN)** và tiếp nối **Khóa luận tốt nghiệp (KLTN)**, việc nhảy ngay vào viết mã nguồn mà chưa khảo sát kỹ lưỡng sẽ dẫn đến nguy cơ đập đi xây lại, lãng phí thời gian và sai lệch hướng tiếp cận khoa học.

Thư mục [`docs/rd-tasks/`](./) là **vườn ươm nghiên cứu (Incubation Chamber)** chứa các bài toán nghiên cứu cốt lõi được khởi tạo bởi **Nguyễn Văn Quang Duy** (`@QuangDuyReal`). Mỗi task (ký hiệu `T01`, `T02`, `T03`,...) là một bài toán đặt ra nhằm:
1. Xác định rõ ràng các nút thắt nghiệp vụ và nghịch lý kỹ thuật còn vướng mắc.
2. Tiến hành điều tra khoa học trên các công trình nghiên cứu trước đây (Literature Review & Previous Work từ ACM, IEEE, VLDB, WWW).
3. Đề xuất kiến trúc giải pháp thích ứng, ma trận tính khả thi và lộ trình phát triển.
4. Tổ chức **nghiệm thu chéo (Cross-Review)** giữa Duy và Hưng để thống nhất 100% trước khi chuyển sang giai đoạn ban hành quyết định kiến trúc và lập trình.

---

## 2. Quy Trình Vòng Đời Của Một R&D Task (The 4-Stage Lifecycle)

Mỗi nhiệm vụ R&D trong thư mục này vận hành nghiêm ngặt qua 4 bước:

```mermaid
flowchart LR
    S1["Bước 1: Khởi Tạo Task<br>(Duy @QuangDuyReal đặt vấn đề)"] --> S2["Bước 2: AI Deep Research & Spikes<br>(Tra cứu SOTA, Previous Work & Giải pháp)"]
    S2 --> S3["Bước 3: Cross-Review & Phản Biện<br>(Duy & Hưng đối soát & chốt phương án)"]
    S3 --> S4["Bước 4: Tốt Nghiệp Nghiên Cứu<br>(Chuyển hóa sang Deliverables, ADR, SPEC)"]
```

### Bước 1: Khởi tạo Task (Problem Inception by Duy)
- Duy xác định một trăn trở nghiệp vụ, nghịch lý dữ liệu hoặc rủi ro công nghệ cần tháo gỡ.
- Tạo file `TXX.md` theo chuẩn cấu trúc 3 câu hỏi kinh điển:
  - `Why this task exists ?`: Nêu rõ bối cảnh và vì sao không thể áp dụng cách làm thông thường.
  - `What should I do ?`: Xác định phạm vi câu hỏi nghiên cứu và nội dung cần phản biện.
  - `Expect result`: Đặt ra mục tiêu đầu ra cụ thể.

### Bước 2: Nghiên cứu chuyên sâu & Thiết kế giải pháp (Deep Research & Architectural Spike)
- Sử dụng phối hợp AI Pair Programming (Google Antigravity / Gemini CLI) cùng kỹ năng chuyên sâu:
  - Tra cứu các bài báo khoa học quốc tế uy tín (Google Scholar, ACM Digital Library, VLDB, IEEE Xplore).
  - Khảo sát các nền tảng thực tế trong công nghiệp (PredictHQ, Devpost, Lu.ma,...).
  - Xây dựng sơ đồ kiến trúc (Mermaid diagram), thuật toán xử lý dữ liệu và ma trận tính khả thi.
  - Cập nhật các nguồn trích dẫn học thuật vào [`docs/academic/references.bib`](../academic/references.bib).

### Bước 3: Nghiệm thu chéo giữa 2 thành viên (Cross-Review & Mutual Alignment)
- Cả hai thành viên đọc kỹ toàn bộ nội dung phản biện.
- Tranh luận và đối chất về tính khả thi thực tế trên tài nguyên hiện có (laptop 16GB RAM, tiến độ 15 tuần).
- Tích vào bảng kiểm tra xác nhận (**Cross-Review & Approval Checklist**) ở cuối task file.

### Bước 4: Tốt nghiệp nghiên cứu (Graduation to Engineering Specs)
Khi task được thông qua, kết quả nghiên cứu sẽ được "tốt nghiệp" và chuyển hóa thành các tài sản kỹ thuật chính thức:
- **Hồ sơ nghiệm thu**: Lưu vết tại [`docs/deliverables/`](../deliverables/) và đồng bộ [`docs/tasks/task-registry.md`](../tasks/task-registry.md).
- **Quyết định kiến trúc bất biến**: Soạn thảo [`docs/adr/00XX-[slug].md`](../adr/).
- **Đặc tả kỹ thuật dữ liệu**: Soạn thảo [`docs/specs/00XX-[slug].md`](../specs/) (Pydantic Schema, API Contracts, Pipeline Definitions).
- **Luận văn tốt nghiệp**: Làm cơ sở cho Chương 2 (Cơ sở lý thuyết) và Chương 3 (Thiết kế hệ thống) của đồ án TLCN/KLTN.

---

## 3. Danh Mục Các Nhiệm Vụ R&D Hiện Có (Active R&D Catalog)

| Task ID | Tiêu đề & Nội dung Trọng tâm | Người Khởi tạo | Trạng thái Nghiên cứu | Tài liệu Nghiệm thu / Kế thừa |
| :---: | :--- | :---: | :---: | :--- |
| **[`T01.md`](./T01.md)** | **Phân tích Nghiệp vụ, Đánh giá Kỹ thuật và Đo lường Tính khả thi**<br>- Tháo gỡ 5 trăn trở nghiệp vụ (Search vs Ingestion, Vai trò Giảng viên, Cold-Start Review, Unstructured Text thành Analytics Data Marts, Tinh giản Lean Stack). | Duy (@QuangDuyReal) | ✅ Đã hoàn thành & Đã duyệt | - Deliverable: [`NT-013`](../deliverables/NT-013-business-technical-feasibility-review.md)<br>- Sprint: [`active-sprint.md`](../tasks/active-sprint.md) |
| **[`T02.md`](./T02.md)** | **Khảo Sát Cuộc Thi, Phản Biện Khả Thi & Thiết Kế Kiến Trúc Thu Thập Thích Ứng Tổng Quát**<br>- Cơ sở khoa học: Cho & Garcia-Molina (Stanford), Chakrabarti, West & Dragut (VLDB 2026).<br>- Phân định phạm vi: TLCN kiểm chứng khả thi trên 5–10 cuộc thi mẫu (on-demand); KLTN mở rộng tự động hóa 4 giai đoạn. | Duy (@QuangDuyReal) | ✅ Đã hoàn thành & Áp dụng (TLCN Lean Scope) | - Deliverable: [`NT-014`](../deliverables/NT-014-competition-landscape-survey.md)<br>- Kế thừa: [`SPEC-0002`](../specs/0002-data-ingestion-and-schema-spec.md) |
| **[`T08_v2.md`](./T08_v2.md)** | **Đặc tả Bài toán và Soạn thảo Phần Mở đầu (Tiểu luận Chuyên ngành KTDL)**<br>- Chuẩn hóa thuật ngữ FIT-HCMUTE (`DIR-009`, `DIR-010`) và toàn văn Chương Mở đầu. | Duy (@QuangDuyReal) | ✅ Đã hoàn thành & Tích hợp Báo cáo | - Deliverable: `NT-017` / [`BaoCao_TieuLuan_ChuyenNganh_KTDL.md`](../academic/BaoCao_TieuLuan_ChuyenNganh_KTDL.md) |
| **[`T13.md`](./T13.md)** | **Khảo Sát & Đánh Giá Tech Stack Lớp Bronze (Object Storage & Open Table Format)**<br>- Khảo sát toàn diện Local SSD, Cloudflare R2, SeaweedFS, Delta Lake, Iceberg.<br>- *Ghi chú áp dụng (`DIR-015`)*: Giai đoạn TLCN (5–10 cuộc thi) dùng cấu hình tối giản (Local + Cloudflare R2 lưu Markdown/Parquet trực tiếp, bỏ nén Zstandard); dành SeaweedFS & compaction quy mô lớn cho KLTN. | Duy (@QuangDuyReal) | ✅ Đã hoàn thành & Chốt cấu hình TLCN/KLTN | - Deliverable: [`NT-018`](../deliverables/NT-018-bronze-storage-and-table-format-evaluation.md) |
| **[`T14_web_and_gold_stack_evaluation.md`](./T14_web_and_gold_stack_evaluation.md)** | **Đánh Giá Tech Stack Web Application, OLTP Backend & Gold Layer Star Schema (2026–2027)**<br>- Ma trận đối sánh Gold Star Schema vs Flat/OBT, PostgreSQL 18 vs SQLite/MySQL/MongoDB, FastAPI vs Litestar/Django Ninja/Flask, Next.js 16 vs Vite/Streamlit, Recharts vs ECharts/Chart.js.<br>- Phân tích tính khả thi ngân sách RAM `<= 2.0 GB` (Core Profile) trên máy trạm 16GB RAM (`DIR-016`). | Hưng (@darktheDE) & Duy (@QuangDuyReal) | ✅ Đã hoàn thành | - Task Registry: `NT-023` (`TASK-W101`)<br>- Kế thừa: [`SPEC-0003`](../specs/0003-gold-dimensional-modeling-spec.md)–[`SPEC-0006`](../specs/0006-docker-infrastructure-and-resource-spec.md) |

---

## 4. Hướng Dẫn Soạn Thảo Task Mới (`T03.md`, `T04.md`,...)

Khi Duy muốn đặt ra một bài toán nghiên cứu mới, hãy tạo file `docs/rd-tasks/TXX.md` theo cấu trúc mẫu dưới đây:

```markdown
# [TXX] Tiêu Đề Bài Toán Nghiên Cứu

> **Người thực hiện**: Đỗ Kiến Hưng (@darktheDE) & Nguyễn Văn Quang Duy (@QuangDuyReal)  
> **Cán bộ hướng dẫn khoa học**: ThS. Trần Quang Khải  
> **Đơn vị**: Khoa Công nghệ Thông tin - Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE)  
> **Chuyên ngành**: Kỹ thuật Dữ liệu (Data Engineering)  
> **Hồ sơ nghiệm thu liên quan**: [Link tới docs/deliverables/ nếu có]

---

## 1. Why this task exists ?
[Mô tả bối cảnh, lý do bài toán nảy sinh và rủi ro nếu không giải quyết triệt để]

## 2. What should I do ?
[Các câu hỏi nghiên cứu, phạm vi khảo sát, bài toán cần giải quyết]

### PHẦN I: CƠ SỞ KHOA HỌC & CÁC CÔNG TRÌNH NGHIÊN CỨU TRƯỚC ĐÂY (PREVIOUS WORK)
[Trích dẫn các bài báo khoa học, lý thuyết toán/xác suất, công nghệ tương đương trên thế giới]

### PHẦN II: THIẾT KẾ GIẢI PHÁP KỸ THUẬT & KIẾN TRÚC
[Sơ đồ luồng dữ liệu Mermaid, thuật toán, schema dữ liệu hoặc giải pháp kiến trúc đề xuất]

### PHẦN III: ĐÁNH GIÁ TÍNH KHẢ THI & QUẢN TRỊ RỦI RO
[Bảng ma trận đánh giá tính khả thi, tài nguyên máy chủ, thời gian thực thi]

## 3. Expect result
[Liệt kê cụ thể sản phẩm đầu ra mong đợi]

---

## 4. Cross-Review & Approval Checklist
- [ ] **Review & Xác nhận bởi Đỗ Kiến Hưng (@darktheDE)**
- [ ] **Review & Xác nhận bởi Nguyễn Văn Quang Duy (@QuangDuyReal)**
- [ ] **Thống nhất thông qua để chuyển hóa sang tài liệu kỹ thuật chính thức**
```

---

## 5. Quy Định Bất Biến (Guardrails)

1. ❌ **Không tự ý code khi chưa cross-review**: Không bắt đầu viết mã nguồn cho các tính năng phức tạp nếu chưa có sự thống nhất và phê duyệt chéo của cả Duy và Hưng trên file R&D task tương ứng.
2. ❌ **Không suy diễn thiếu căn cứ khoa học**: Mọi đề xuất kiến trúc thu thập, trích xuất hay mô hình hóa dữ liệu đều phải có căn cứ từ các công trình nghiên cứu được trích dẫn trong [`docs/academic/references.bib`](../academic/references.bib) hoặc thực tiễn của các nền tảng hàng đầu thế giới.
3. ⚠️ **Tuân thủ quy chuẩn Git (`DIR-028`)**: Chỉ chạy lệnh ghi Git (`git add`, `git commit`, `git push`, `git merge`) khi có yêu cầu rõ ràng từ tác giả; nghiêm cấm `force-push` lên `main` và commit secret/dump dữ liệu.
4. 🛡️ **Nguyên tắc "Tabula Rasa" trong nghiên cứu công nghệ**: Quên đi các công nghệ đã setup sẵn hoặc có tên trong repo/readme (vì đó chỉ là tài liệu mẫu sơ khai chưa qua kiểm chứng). Phải nghiên cứu khách quan từ đầu dựa trên bản chất bài toán (first principles), phân tích ưu/nhược điểm (pros/cons) và điều kiện chuyển đổi cụ thể.
5. ⚖️ **Phản biện nội bộ trước khi chốt ADR**: Kết quả nghiên cứu là tài liệu/luận cứ để hai tác giả (Hưng & Duy) thảo luận, bảo vệ và phản biện lẫn nhau. Tuyệt đối không tự ý viết ADR hoặc áp đặt công nghệ vào dự án cho đến khi hoàn tất phản biện và đạt đồng thuận hoàn toàn.
