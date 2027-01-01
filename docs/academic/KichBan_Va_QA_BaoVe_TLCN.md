# Kịch bản Thuyết trình & Bộ Câu hỏi Phản biện Hội đồng (`TASK-ACD-01`)

> **Tài liệu đồng hành cho**: [`Slide_BaoVe_TLCN.html`](./Slide_BaoVe_TLCN.html) (16 slide, nền `RTIC - HCMUTE.png`)  
> **Đề tài**: *Xây dựng hệ thống thu thập, xử lý dữ liệu và nền tảng hỗ trợ sinh viên tham gia các cuộc thi học thuật, công nghệ*  
> **Bộ môn**: Hệ Thống Thông Tin — Khoa Công nghệ Thông tin, Trường Đại học Công nghệ Kỹ thuật TP.HCM  
> **GVHD**: ThS. Trần Quang Khải (`khaitq@hcmute.edu.vn`) | **SVTH**: Đỗ Kiến Hưng (`23133030@student.hcmute.edu.vn`) & Nguyễn Văn Quang Duy (`23110086@student.hcmute.edu.vn`)  
> **Ngày báo cáo**: `03/01/2027` | **Khung thời gian**: **15 phút trình bày slide** + **5 phút chạy thử trực tiếp (Demo)** + **10 phút hỏi đáp Hội đồng**

---

## Phần 1: Kịch bản Thuyết trình 15 Phút (16 Slide)

Trọng tâm trình bày bám sát ngành **Kỹ thuật Dữ liệu**: ở mỗi tầng pipeline luôn nêu rõ **`Input → Xử lý → Output`**. Phần AI/RAG giữ ở mức ứng dụng cơ bản trên dữ liệu sạch, tránh phân tích chi tiết mô hình để phù hợp định hướng đề tài.

| Slide | Tiêu đề | Người nói | Thời lượng | Điểm nhấn ngắn gọn cần nói |
| :-: | :--- | :---: | :---: | :--- |
| **01** | Trang bìa | Hưng / Duy | `0.5'` | Chào Hội đồng, nêu tên đề tài và ngày báo cáo 03/01/2027. |
| **02** | GVHD & Nhóm Thực hiện | Duy | `0.5'` | Giới thiệu ThS. Trần Quang Khải (`khaitq@hcmute.edu.vn`), hai sinh viên và phần phân công công việc chính của mỗi người. |
| **03** | Agenda | Duy | `0.5'` | Nêu bố cục 5 phần trả lời đúng 3 câu hỏi *Làm gì? Làm như thế nào? Kết quả ra sao?*, chốt thời lượng 15 phút slide + 5 phút demo. |
| **04** | Đặt vấn đề & Tính cấp thiết | Duy | `1.0'` | Nêu 4 rào cản thực tế: thông tin phân tán, thể lệ dài khó tra cứu, thiếu công cụ lập đội gửi GVHD và thiếu số liệu thống kê xu hướng cho bốn nhóm người dùng (sinh viên, nhóm dự thi, GVHD, quản trị). |
| **05** | Mục tiêu & Phạm vi | Duy | `1.0'` | Chốt phạm vi 15 tuần TLCN (cuộc thi CNTT, AI, Dữ liệu, An toàn thông tin 2025–2027, đám mây miễn phí). Nêu rõ phần mở rộng dự kiến ở KLTN: nhập liên kết duyệt thủ công, quản trị tạo/sửa/xóa, 100–500 cuộc thi, lưu lịch sử biến đổi và khảo sát thực tế. |
| **06** | Kiến trúc Tổng thể | Hưng & Duy | `1.5'` | Đọc sơ đồ theo trục trái → phải: Input (website cuộc thi, RSS, Sitemap) → Xử lý (Medallion Lakehouse trên Cloudflare R2, kiểm định Silver/Gold, tách tải OLAP/OLTP) → Output (15 bảng Parquet/DuckDB, cổng Web và tra cứu thể lệ có nguồn). |
| **07** | Discovery & Lớp Đồng (Bronze) | Duy | `1.0'` | Input: Seed URL, Sitemap/RSS, Search API (`< 5%` hạn mức). Xử lý: chuẩn hóa RFC 3986, lọc URL nhiễu, kiểm tra `ETag`, render JS bằng Crawl4AI, băm `SHA-256` và khóa ghi đè `HTTP 412`. Output: Raw Rendered HTML bất biến phân vùng theo ngày trên R2. |
| **08** | Lớp Bạc (Silver) & Delta Lake | Hưng | `1.5'` | Input: Raw HTML từ Bronze. Xử lý: làm sạch HTML → Markdown, lọc phạm vi 2025–2027, trích xuất lai theo Schema Pydantic, khử trùng 5 bước (ER), chốt chặn ODCS và ghi phiên bản ACID bằng Delta Lake (`delta-rs`). Output: Markdown sạch + 3 bảng Parquet/Delta (`65` cột). |
| **09** | Lớp Vàng (Gold) & OLAP | Hưng | `1.0'` | Dùng sơ đồ lược đồ hình sao Kimball (`ch2_gold_star_schema_erd.png`): Input là 3 bảng Silver. Xử lý: DuckDB in-memory, gán khóa thay thế, bảng cầu trọng số `1/n` chống cộng trùng giải thưởng, tính trạng thái đăng ký động và bộ nhớ đệm. Output: 9 bảng lõi Star Schema và 6 bảng tổng hợp. |
| **10** | Tra cứu Thể lệ (RAG Cơ bản) | Duy | `1.5'` | Dùng sơ đồ RAG cơ bản (`traditional-rag.png`), giữ phạm vi ứng dụng tiêu chuẩn: Input là văn bản thể lệ sạch (Silver) + thông tin cấu trúc (Gold); Xử lý chia đoạn văn bản, tạo vector & lưu Qdrant, truy xuất đúng cuộc thi; Output là câu trả lời ngắn gọn kèm nguồn URL gốc (từ chối khi ngoài dữ liệu). |
| **11** | Lớp Phục vụ & CSDL OLTP | Hưng | `1.0'` | Input: bảng Gold (chỉ đọc) + thao tác người dùng. Xử lý: tách tải OLAP (`DuckDB`) khỏi OLTP (`PostgreSQL 18`, 8 bảng), dùng khóa mức hàng chống tranh chấp khi xin vào đội và giao tiếp qua hợp đồng OpenAPI. Output: cổng Web trung lập (Tra cứu, Thống kê, Mini-CV, Ghép đội, Phiếu in A4). |
| **12** | Kết quả đạt được | Duy & Hưng | `1.5'` | Đọc nhanh các số liệu chính: `38` tệp HTML gốc (`~18 MB`), `25` cuộc thi thật + `20` mẫu thử 2027 = `45` cuộc thi, `3` phiên bản Delta Lake (`v0 -> v2`), `15` bảng Parquet lớp Vàng (`7,84 tỷ VNĐ`, đọc đệm `< 1 ms`), `488` đoạn văn bản RAG, `12` cuộc thi đang mở, `93%` miễn phí và `240` bài kiểm thử tự động. |
| **13** | Demo Hệ thống Trực tiếp | Hưng & Duy | `5.0'` | Giới thiệu nhanh 2 ảnh trang chủ (`pic002.png`) và trang thống kê (`pic001.png`), sau đó chuyển sang trình duyệt chạy 4 bước demo theo Phần 2 bên dưới. |
| **14** | Kết luận, Hạn chế & KLTN | Hưng & Duy | `1.0'` | Chốt 4 kết quả chính, thừa nhận thẳng 4 hạn chế (pháp lý/ổn định khi cào diện rộng, SCD Type 1, chưa gợi ý đội tự động, chưa khảo sát SUS) và nêu 4 hướng nâng cấp ở KLTN (`URL-to-Extract + HITL`, CRUD, 100–500 cuộc thi + SCD2, WCAG/SUS). |
| **15** | Tài liệu Tham khảo | — | `0.25'` | Nhấn mạnh 10 tài liệu nền tảng Kỹ thuật Dữ liệu đánh số liên tục `[1]–[10]`. |
| **16** | Cảm ơn & Hỏi đáp | Hưng & Duy | `0.25'` | Cảm ơn Hội đồng và GVHD ThS. Trần Quang Khải, mở phần hỏi đáp. |

---

## Phần 2: Kịch bản Demo Trực tiếp (5 Phút) & Checklist `T-15 Phút`

### Checklist chuẩn bị trước giờ bảo vệ (`T-15 phút`)
1. Mở trước `https://acdp-platform.vercel.app` để đánh thức máy chủ Render Free (`~30s` lần đầu).
2. Đăng nhập sẵn tài khoản sinh viên thử nghiệm ở một tab và tài khoản quản trị ở một tab riêng.
3. Mở sẵn terminal tại thư mục dự án để chạy lệnh kiểm chứng Delta Lake Time Travel (không phụ thuộc mạng web).
4. Kiểm tra Docker local và video quay dự phòng sẵn sàng trong trường hợp mất Internet hội trường.

### 4 bước Demo trực tiếp (`5.0 phút`)
1. **Khám phá & Thống kê (`1.0 phút`)**: Vào `/competitions`, lọc cuộc thi `Đang mở` + `Miễn phí`, bấm `Nguồn tham khảo` kiểm tra đúng trang gốc; chuyển sang `/dashboard` chỉ ra 4 KPI và phân bố mùa vụ học kỳ.
2. **Tra cứu thể lệ có nguồn (`1.0 phút`)**: Mở `/copilot`, chọn một cuộc thi cụ thể, đặt 1 câu về quy chế đội thi để thấy câu trả lời có link nguồn chính thức; đặt thêm 1 câu ngoài dữ liệu để kiểm chứng hệ thống từ chối an toàn.
3. **Hồ sơ, Lập đội & Phiếu in A4 (`1.5 phút`)**: Mở `/profile` (Mini-CV & tệp PDF), vào trang chi tiết cuộc thi thao tác lập/xin vào đội, sau đó mở `/teams/[id]` chế độ xem trước in khổ A4 gửi giảng viên.
4. **Quản trị & Delta Lake Time Travel (`1.5 phút`)**: Mở `/admin` kiểm tra trạng thái kết nối 3 kho dữ liệu; chuyển sang terminal chạy:
   ```powershell
   uv run python -m acdp.v2.delta_storage history --limit 5
   uv run python -m acdp.v2.delta_storage compare --from-version 1 --to-version 2
   ```

---

## Phần 3: Ngân hàng 15 Câu hỏi Phản biện Hội đồng

Mỗi câu trả lời tuân theo cấu trúc 4 phần: `Khẳng định trực diện → Cơ sở kiến trúc → Minh chứng → Đánh đổi & Hướng xử lý`.

### A. Nhóm Kỹ thuật Dữ liệu & Kiến trúc (11 câu trọng tâm)

| # | Câu hỏi phản biện | Khẳng định trực diện | Cơ sở kiến trúc & Minh chứng | Đánh đổi & Hướng xử lý |
| :-: | :--- | :--- | :--- | :--- |
| **1** | Tại sao lớp Đồng (Bronze) lưu Raw Rendered HTML thay vì Markdown đã làm sạch? | Bảo toàn dữ liệu gốc và cho phép xử lý lại (reprocess) khi đổi luật bóc tách. | Bronze không biến đổi nghiệp vụ; Markdown sạch sinh ở đầu Silver. Tệp HTML băm `SHA-256` và khóa ghi đè `HTTP 412` trên R2. | Tốn dung lượng hơn Markdown, nhưng quy mô cuộc thi sinh viên (`< 100 MB`) nằm gọn trong gói miễn phí `10 GB` của R2. |
| **2** | Tại sao dùng `Crawl4AI` + `Playwright` thay vì `requests` / `BeautifulSoup`? | Nhiều cổng cuộc thi là SPA cần thực thi JavaScript mới hiện lịch trình và thể lệ. | `Crawl4AI` kết xuất DOM đầy đủ trước khi lưu HTML; phía trước ưu tiên Sitemap/RSS và `ETag` để bỏ qua trang không đổi (`0` file thừa khi chạy lặp). | Tốn RAM và thời gian hơn `requests`, nên chạy theo yêu cầu trên tập hạt giống; lịch định kỳ chuyển sang KLTN. |
| **3** | Vì sao dùng Search API (Tavily/Exa) có kiểm soát hạn mức thay vì chỉ dùng RSS cố định? | Cuộc thi sinh viên phân tán trên nhiều tên miền mới mỗi năm nên RSS cố định dễ bỏ sót. | Discovery 3 tầng: tầng 1 miễn phí (RSS/Sitemap/Seed), tầng 2 Search API trần `< 5%` quota tháng, tầng 3 lọc nhiễu & kiểm tra `ETag`. | Có thể sót bài đăng kín trên mạng xã hội; KLTN bổ sung luồng `URL-to-Extract + HITL` nhập tay. |
| **4** | Lớp Bạc làm thế nào để bảo đảm tính tất định của Kỹ thuật Dữ liệu khi trích xuất? | Kết hợp luật tất định (DOM/Regex) với trích xuất theo lược đồ `Pydantic v2`, không giao toàn quyền cho LLM. | Luật tất định khóa URL nguồn, ngày ISO-8601 và phạm vi năm `2025–2027`; LLM chỉ bóc tách trường văn bản tiếng Việt rồi qua Pydantic & ODCS Gate (lỗi sẽ bị Quarantine). | Cần bảo trì song song luật và câu lệnh trích xuất; KLTN bổ sung bước kiểm duyệt thủ công (HITL DQ Review). |
| **5** | Khử trùng thực thể (ER) xử lý sao khi trùng đa nguồn hoặc lặp mùa 2025/2026? | Tách bạch năm mùa giải trước khi gộp trùng đa nguồn để không gộp nhầm giải thường niên. | Pipeline 5 bước: chuẩn hóa URL, phân khối theo `season_year`, so khớp, gom cụm và giữ nguồn uy tín hơn (lưu vết vào `merged_source_urls`). Phân khối giúp cắt tỉa cặp thừa. | Cần hiệu chỉnh ngưỡng so khớp và từ điển viết tắt khi mở rộng 100–500 cuộc thi ở KLTN. |
| **6** | Vì sao tích hợp Delta Lake (`delta-rs`) ở Silver mà chưa thay toàn bộ Gold? | Silver chịu nhiều thao tác MERGE, gộp trùng và sửa lỗi nên cần ACID và Time Travel trước tiên. | `delta-rs` ghi trực tiếp lên R2 không cần Spark, hỗ trợ `history`, `compare`, `restore` (`v0 → v1 → v2` demo CLI); Gold dựng lại nhanh từ Silver nên giữ Parquet thuần cho DuckDB. | Khóa ghi trên R2 phụ thuộc conditional put; KLTN sẽ đánh giá catalog quản trị hoặc Iceberg/DuckLake khi nhiều tác vụ ghi song song. |
| **7** | Hợp đồng dữ liệu ODCS chặn lỗi gì trước khi dữ liệu xuống lớp Vàng? | Đóng vai trò cầu dao ngắt mạch (Fail-Fast) bảo vệ độ tin cậy thống kê. | Kiểm tra 2 tầng: ràng buộc từng dòng (Pydantic) và ràng buộc toàn bảng/tham chiếu khóa ngoại (DuckDB SQL) để chặn sai năm, URL rác, trùng hạng giải thưởng. | Bản ghi lỗi bị loại khỏi luồng xuất bản thay vì tự vá đoán; lưu log để rà soát thủ công. |
| **8** | Tại sao lớp Vàng dùng Star Schema kèm bảng cầu `1/n` thay vì 1 bảng phẳng (OBT)? | Một cuộc thi có nhiều lĩnh vực và nhiều BTC nên bảng phẳng dễ gây cộng trùng quỹ giải thưởng khi `JOIN`. | Thiết kế 2 tầng: 9 bảng lõi Star Schema (`bridge_competition_domain`, `bridge_competition_organizer` trọng số `1/n`) bảo toàn số học, rồi xuất sẵn 6 OBT Marts cho web đọc nhanh. | Số tệp Parquet nhiều hơn (`15` tệp), nhưng nhờ lớp đệm bộ nhớ nên tốc độ phản hồi web rất thấp. |
| **9** | Tại sao tách DuckDB (OLAP) và PostgreSQL 18 (OLTP) thay vì dồn chung vào PostgreSQL? | Hai loại tải có đặc tính truy cập ngược nhau và việc tách biệt tối ưu gói miễn phí. | Dữ liệu cuộc thi ít ghi/quét cột → DuckDB `read_only=True` + `TTL Cache`; dữ liệu người dùng, hồ sơ, ghép đội ghi đồng thời → PostgreSQL 18 khóa hàng `SELECT ... FOR UPDATE` (`[200, 409]`). | Phải duy trì liên kết lỏng qua `competition_key` và sao lưu định kỳ hai kho riêng biệt. |
| **10** | Vì sao TLCN chưa cào diện rộng và chưa nâng cấp Gold lên SCD Type 2? | Mục tiêu 15 tuần là chứng minh vững pipeline đầu-cuối và quản trị chất lượng trước khi mở rộng. | Cào rộng vướng rào cản pháp lý và đổi cấu trúc HTML → KLTN bổ sung `URL-to-Extract + HITL` & CRUD. SCD Type 2 gắn với tính năng nhắc đổi hạn qua Email ở KLTN. | Chưa tự cập nhật ngay khi BTC đổi hạn; hiện người vận hành chạy lại pipeline theo đợt. |
| **11** | Hai thành viên phân chia công việc cụ thể ra sao? | Phân công theo hai giai đoạn nền V1 và mở rộng V2, truy vết trực tiếp bằng lịch sử Git. | Duy làm môi trường `uv`, 7 mẫu đầu, crawler & lược đồ V1, RAG cơ bản, báo cáo nền và sơ đồ Chương 2. Hưng làm Discovery 3 tầng, xử lý lai, ER, ODCS, Delta Lake, Gold Kimball, Web/OLTP, Cloud. | Cả hai cùng nắm luồng tổng thể để phối hợp thuyết trình và xử lý tình huống demo. |

### B. Nhóm AI / RAG (4 câu — phạm vi cơ bản, phòng thủ trước Hội đồng chuyên AI)

| # | Câu hỏi phản biện | Khẳng định trực diện | Cơ sở kiến trúc & Minh chứng | Đánh đổi & Hướng xử lý |
| :-: | :--- | :--- | :--- | :--- |
| **12** | Đóng góp chính của đề tài ở phần RAG là gì? Có tự huấn luyện mô hình không? | Không. Đây là đồ án Kỹ thuật Dữ liệu nên nhóm không đề xuất thuật toán AI mới hay tinh chỉnh mô hình. | Chỉ áp dụng RAG tiêu chuẩn trên dịch vụ có sẵn; giá trị nằm ở khâu chuẩn hóa dữ liệu đầu vào (Markdown sạch từ Silver + metadata từ Gold) trước khi nạp Qdrant. | Chưa giải quyết suy luận đa bước phức tạp; KLTN ưu tiên tối ưu định tuyến hạn mức và trải nghiệm người dùng. |
| **13** | Hệ thống hạn chế trả lời sai hoặc bịa link thể lệ bằng cách nào? | Dựa vào kiểm soát dữ liệu và bộ lọc nguồn thay vì chỉ trông chờ vào câu lệnh nhắc. | Mỗi đoạn văn bản trong Qdrant gắn khóa cuộc thi và URL chính thức từ Silver; khi hỏi một cuộc thi cụ thể, truy vấn khóa cứng trong phạm vi đó và từ chối câu hỏi ngoài dữ liệu. | Nếu thể lệ chỉ nằm trong ảnh poster chưa OCR hoặc chưa thu thập đủ, trợ lý sẽ từ chối trả lời thay vì suy đoán. |
| **14** | Vì sao gọi API đám mây miễn phí thay vì chạy mô hình cục bộ (Ollama)? | Để cổng web chạy trực tuyến `$0/tháng` và dễ truy cập trực tiếp trong buổi bảo vệ. | Máy chủ Render Free (`512 MB` RAM, thay thế Hugging Face Spaces Docker do yêu cầu gói trả phí để tạo mới Docker Space) không đủ chạy mô hình cục bộ nên tầng nhúng/sinh văn bản được tách ra gọi API bên ngoài kèm chuỗi dự phòng. | Phụ thuộc độ trễ mạng và hạn mức miễn phí; có thể chuyển lại đầu cuối nội bộ tương thích OpenAI và sang KLTN sẽ cân nhắc chuyển backend sang Cloudflare Workers (`*.workers.dev`). |
| **15** | Vì sao tách riêng dữ liệu cấu trúc (DuckDB/Gold) với kho văn bản (Qdrant)? | Con số định lượng (giải thưởng, hạn chót, sĩ số) cần chính xác tuyệt đối, không dùng tìm kiếm gần đúng. | Chỉ số định lượng và bộ lọc đọc thẳng từ bảng Gold đã qua kiểm định; Qdrant chỉ tra cứu các đoạn điều khoản thể lệ dài dạng văn bản tự nhiên. | Cần đồng bộ giữa Gold và Qdrant sau mỗi đợt chạy lại pipeline để tránh lệch số lượng cuộc thi. |

---

## Phần 4: Ghi chú Đối chiếu Báo cáo Đã nộp (`THESIS-SUBMITTED-VER.md`) & Bản triển khai Hiện tại

Sau khi nộp bản báo cáo `THESIS-SUBMITTED-VER.md`, nhóm đã đồng bộ mã nguồn (`TASK-FIN-06`, 7 hạng mục WS1–WS7) để khớp sát các mô tả kỹ thuật trong báo cáo mà không phá vỡ bất biến dữ liệu (`15` Gold Parquets, `293` cột RTM, thương hiệu giao diện trung lập):

- **Khớp hoàn toàn trong mã nguồn**: sắp xếp hạn chót ISO `deadline_asc` (`dim_date.full_date`), Online Hybrid RAG (BM25 RRF + Cloudflare Workers AI `@cf/baai/bge-reranker-base`), ghép đội bù trừ vector kỹ năng (`team_matching.py`), `8` trường metadata Silver trên trang chi tiết/phiếu đội, Discovery `18` seed/`5` hub/`2` RSS kèm bộ phân tích `HTMLParser` dự phòng, lịch học vụ `22–22–4` tuần (`HK1 · HK2 · Hè`), DuckDB SQL ER blocking (`n >= 100`), và workflow tự động làm mới Discovery hằng tuần (`pipeline-discovery-refresh.yml`).
- **Hạng mục hạ tầng giải trình với Hội đồng**: Backend chạy trên **Render Free** (`https://acdp-api.onrender.com`, `512 MB` RAM) thay vì **Hugging Face Spaces Docker** (do chính sách gói trả phí của HF đối với Docker Space mới); lộ trình KLTN dự kiến chuyển backend sang **Cloudflare Workers (`*.workers.dev`)**.
