# Phân công đóng góp của Nguyễn Văn Quang Duy và truy vết V1–V2

## 1. Mục đích và nguyên tắc xác định

Tài liệu này xác định phần việc của Nguyễn Văn Quang Duy (`@QuangDuyReal`) trong ACDP V1, các thành phần được giữ lại khi phát triển V2 và phạm vi kiến thức Duy cần chuẩn bị cho báo cáo Tiểu luận chuyên ngành. Kết luận dựa trên lịch sử Git, mã nguồn còn tồn tại và sổ task trong repo.

Ba mức bằng chứng được sử dụng độc lập:

1. Đóng góp mã trực tiếp. Commit có tác giả `Duy Nguyễn` hoặc `Nguyen Van Quang Duy` và thay đổi tệp cụ thể.
2. Kế thừa kỹ thuật. V2 giữ lại cấu trúc, lớp hoặc hàm có nguồn gốc từ V1, sau đó bổ sung kiểm định hoặc thay đổi kiến trúc.
3. Khởi tạo nghiên cứu. Tài liệu task ghi Duy là người đặt bài toán hoặc phụ trách nghiên cứu; mức này không đồng nghĩa Duy triển khai code V2.

Các task có trường `owner: "Hung & Duy"` chỉ thể hiện trách nhiệm chung. Trường này không được dùng riêng lẻ để kết luận ai trực tiếp viết code.

## 2. Bằng chứng từ lịch sử Git

Tại mốc commit `8795933` ngày 10/12/2026, lịch sử Git ghi nhận 26 commit mang danh tính của Duy, gồm 20 commit không phải merge. Các commit trực tiếp liên quan đến pipeline và RAG gồm:

| Commit | Ngày | Nội dung được ghi nhận |
| :--- | :---: | :--- |
| `0f2a7da` | 10/10/2026 | Khởi tạo môi trường `uv`, package Python và dependency lock |
| `0a33d54` | 10/10/2026 | Thêm dữ liệu HTML/Markdown của 7 cuộc thi mẫu |
| `db48853` | 24/10/2026 | Tạo crawler Bronze và extraction Silver V1 |
| `b345123` | 04/11/2026 | Thêm Pydantic schema và Instructor extraction |
| `0d54ebe` | 07/11/2026 | Tạo chatbot RAG dùng Gradio |
| `887095a` | 07/11/2026 | Hiệu chỉnh chatbot |
| `db1e559` | 15/11/2026 | Mở rộng dữ liệu crawl và extraction |
| `1a53690` | 21/11/2026 | Chuyển embedding sang Cloudflare BGE-M3 và generation sang Gemini |
| `8d22d49` | 22/11/2026 | Chuyển RAG serving từ Ollama sang Cloud API |
| `9cce59a` | 23/11/2026 | Chuyển pipeline V1 sang R2-only, đổi chatbot thành Qdrant ingest và cập nhật Gold/flow |

Nhóm commit `33ce140`, `49263fe`, `1447a47` và `254ce7e` tạo hoặc cập nhật `FINAL-REPORT.MD` cùng các sơ đồ kiến trúc Chương 2.

Số dòng còn được Git quy cho Duy trước đợt bổ sung attribution này:

| Tệp | Dòng của Duy | Tỷ lệ xấp xỉ |
| :--- | ---: | ---: |
| `src/acdp/1_crawl_to_bronze.py` | 277/291 | 95% |
| `src/acdp/2_instruction.py` | 628/696 | 90% |
| `src/acdp/schemas.py` | 256/279 | 92% |
| `src/acdp/3_ingest_to_qdrant.py` | 388/396 | 98% |
| `src/acdp/4_analytics_gold.py` | 334/1.555 | 21% |
| `src/acdp/api/services/rag_service.py` | 75/1.781 | 4% |
| `FINAL-REPORT.MD` | 1.706/1.725 | 99% |

Các tỷ lệ trên phản ánh dòng hiện còn tồn tại tại mốc đo, không phải tỷ lệ sở hữu trí tuệ hoặc tỷ lệ chấm điểm cá nhân.

## 3. Nội dung Duy thực hiện trong V1

### 3.1. Khởi tạo và dữ liệu mẫu

Duy khởi tạo môi trường Python dùng `uv` và đưa 7 nguồn cuộc thi thực tế vào repo dưới dạng HTML/Markdown. Tập dữ liệu này là đầu vào ban đầu để kiểm tra crawler, extraction và chatbot.

### 3.2. Bronze và Silver

Duy xây crawler Crawl4AI, tải nội dung lên Cloudflare R2, làm sạch Markdown và dùng Instructor kết hợp Pydantic để chuyển văn bản phi cấu trúc thành JSON. Các lớp nghiệp vụ cốt lõi do Duy tạo gồm `Competition`, `PrizeTier`, `TimelineStage` và `CompetitionExtractionResult`.

### 3.3. RAG và cloud model

Duy tạo chatbot Gradio, semantic chunking, Qdrant ingest và cơ chế gắn URL nguồn cho từng đoạn. Các bước sau chuyển embedding từ Ollama sang Cloudflare Workers AI `@cf/baai/bge-m3`, dùng Gemini để sinh câu trả lời và chuyển chatbot monolithic thành luồng ingest phục vụ API.

### 3.4. Gold và orchestration

Trong commit `9cce59a`, Duy sửa pipeline để đọc Silver trực tiếp từ R2, dựng DuckDB trong bộ nhớ, xuất Silver/Gold Parquet lên R2 và điều chỉnh flow V1. Phần Kimball nền trước đó không được quy toàn bộ cho Duy; đóng góp của Duy trong nhóm này giới hạn ở refactor cloud/R2 và các hàm còn được Git ghi nhận.

### 3.5. Báo cáo và sơ đồ

Duy tạo báo cáo chính và các sơ đồ về pipeline tổng thể, Bronze, Silver, Gold, RAG, Cloud Deployment, OLTP ERD và Orchestration. Vì vậy, Duy cần giải thích được cấu trúc và luồng mũi tên của những sơ đồ này, ngay cả khi phần code V2 tương ứng do Hưng triển khai.

## 4. Ma trận rollover từ V1 sang V2

| Nền V1 của Duy | Nội dung được giữ lại | Phần Hưng cải tiến ở V2 | Mã nguồn hiện tại |
| :--- | :--- | :--- | :--- |
| Crawl4AI và R2 Bronze | Công cụ render, upload R2, query expansion | Discovery ba tầng, raw HTML, provenance, SHA-256, immutability và idempotency | `v2/discovery.py`, `v2/bronze_crawl.py` |
| Instructor và Pydantic | Structured extraction và schema enforcement | Hybrid deterministic sandwich, official-site resolution, pre/post guard | `v2/silver_transform.py` |
| `Competition`, `PrizeTier`, `TimelineStage` | Thực thể nghiệp vụ và placeholder cleanup | Natural key, season identity, typed dates, eligibility và lineage | `v2/schemas.py` |
| JSON Silver trên R2 | Key taxonomy và snapshot theo ngày | ODCS contract, quarantine, entity resolution và Golden Dataset | `v2/data_contracts.py`, `v2/entity_resolution.py` |
| DuckDB và Parquet trên R2 | In-memory build và cloud export | Two-Tier Gold, 9 core tables, 6 marts, reconciliation và integrity gate | `v2/gold_star_schema.py`, `v2/gold_validate.py` |
| Qdrant, BGE-M3 và semantic chunking | Vector ingest, retry và citation prefix | Silver/Gold Dual-Layer RAG, UUIDv5 idempotency và payload indexes | `v2/rag_ingest.py` |
| Cloud embedding trong API | Cloudflare BGE-M3 thay Ollama | Citation enforcement, abstention, cache và provider fallback | `api/services/rag_service.py` |
| Flow V1 | Trình tự Bronze–Silver–Gold–Qdrant | Prefect 3 DAG, release gates, dry-run và run manifest | `v2/flow/medallion_pipeline.py` |

## 5. Truy vết symbol trong V2

| Module V2 | Symbol có lineage từ V1 | Loại kế thừa |
| :--- | :--- | :--- |
| `bronze_crawl.py` | `upload_to_bronze`, `_extract_query_list`, `_attach_crawler_patches` | Mã và cấu trúc xử lý |
| `silver_transform.py` | `parse_bronze_key`, `clean_markdown_text`, `extract_competition_hybrid` | Mã nền và phương pháp extraction |
| `schemas.py` | `clean_placeholder`, `PrizeTier`, `TimelineStage`, `Competition`, `CompetitionExtractionResult` | Data contract V1 được mở rộng |
| `rag_ingest.py` | `EmbeddingRateLimitError`, `CloudflareWorkersAIEmbeddings`, `build_chunker`, `chunk_single_document`, `ensure_collection`, `ingest` | Mã nền Qdrant/embedding |
| `gold_star_schema.py` | `load_silver_competitions_from_r2`, `export_silver_parquet`, `export_gold_parquet_and_sync_r2`, `build_gold_star_schema` | Refactor R2 V1 được mở rộng |
| `flow/medallion_pipeline.py` | `medallion_lakehouse_flow` | Tiến hóa orchestration |
| `api/services/rag_service.py` | `CloudflareBgeM3Embedder`, `_get_embeddings` | Chuyển Ollama sang Cloudflare |

`v2/discovery.py` chỉ ghi nhận nguồn nghiên cứu từ `T02/NT-014`. Không có bằng chứng Git cho thấy Duy triển khai code Discovery V2. Các module Data Contract, Entity Resolution, Gold Validation, Ragas gate, CI/CD, security và frontend là phần mới, không được gắn là code của Duy.

## 6. Nội dung nghiên cứu do Duy khởi tạo hoặc phụ trách

| Mã | Nội dung | Mức trách nhiệm ghi nhận |
| :--- | :--- | :--- |
| `T01/NT-013` | Phân tích nghiệp vụ và tính khả thi | Khởi tạo bài toán, cùng phản biện |
| `T02/NT-014` | Khảo sát cuộc thi và phạm vi ingestion | Khởi tạo bài toán, nền nghiên cứu Discovery |
| `T08_v2/NT-017` | Đặc tả bài toán và phần mở đầu báo cáo | Phụ trách nội dung học thuật |
| `T13/NT-018` | Đánh giá lưu trữ Bronze và table format | Lead Researcher & Business Data |
| `T14/NT-023` | Đánh giá Web, OLTP và Gold stack | Đồng nghiên cứu với Hưng |
| `NT-005` | Thư viện BibTeX | Owner trong task registry |

## 7. Phạm vi Duy cần học cho báo cáo

### 7.1. Cần học sâu

1. Luồng V1: URL → Crawl4AI → Bronze R2 → Instructor/Pydantic → Silver JSON → DuckDB/Parquet → Qdrant → Gemini.
2. Cấu trúc R2 và lý do dùng Medallion Bronze–Silver–Gold.
3. Cách Instructor ép LLM trả dữ liệu theo Pydantic schema.
4. Ý nghĩa và validator chính của `Competition`, `PrizeTier`, `TimelineStage`.
5. Semantic chunking, BGE-M3 1.024 chiều, Qdrant retrieval và citation prefix.
6. Khác biệt giữa RAG V1 và Dual-Layer RAG V2.
7. Vai trò của DuckDB, Parquet, dimension, fact và bridge ở mức phần Duy đã chỉnh.
8. Hạn chế V1 dẫn đến các cải tiến V2.
9. T01, T02, T08_v2, T13 và phần đồng nghiên cứu T14.

### 7.2. Chỉ cần hiểu tổng quan

Duy cần đọc được sơ đồ và giải thích mục đích của PostgreSQL OLTP, FastAPI, Next.js, Prefect, cloud deployment, CI/CD và security. Duy không cần trình bày chi tiết thuật toán hoặc code của các phần này nếu Hưng là người phụ trách trả lời.

### 7.3. Hưng chịu trách nhiệm kỹ thuật chính

Hưng phụ trách Discovery ba tầng, Data Contract, Entity Resolution, Golden Dataset, Gold Validation, lineage/manifest, Ragas gate, backend, frontend, authentication, security, CI/CD và production deployment.

## 8. Phân công trình bày đề xuất

| Thành viên | Phần trình bày chính |
| :--- | :--- |
| Quang Duy | Bài toán, dữ liệu mẫu, Bronze/Silver V1, schema, RAG baseline, nghiên cứu và lý do chuyển V1→V2 |
| Kiến Hưng | Cải tiến V2, DQ gates, Entity Resolution, Gold Validation, Dual-Layer RAG, Web, security và production |
| Cả hai | Kiến trúc tổng thể, kết quả, hạn chế và hướng phát triển |

## 9. Nhật ký truy vấn và nguồn tham khảo

| Truy vấn | Mục đích | Nguồn |
| :--- | :--- | :--- |
| `Python PEP 257 docstring conventions official attribution comments` | Chuẩn hóa cấu trúc docstring | https://peps.python.org/pep-0257/ |
| `GitHub repository contributor attribution documentation best practices` | Đối chiếu cách tài liệu hóa đóng góp trong repo | https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/setting-guidelines-for-repository-contributors |

Bằng chứng nội bộ được đối chiếu bằng `git log --author=Duy`, `git show`, `git blame`, `docs/tasks/tasks-data.json` và `docs/rd-tasks/README.md`.
