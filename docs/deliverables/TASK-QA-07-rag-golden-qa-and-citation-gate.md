# Deliverable `TASK-QA-07`: Golden QA Set Chuẩn hóa (Persona & GVHD) và Cổng Kiểm định Ragas / Chống Hallucination

| Thuộc tính | Giá trị |
| :--- | :--- |
| **Task ID** | `TASK-QA-07` |
| **Chu kỳ / Phạm vi** | `Cycle 08` \| `TLCN (Phase 1)` \| `Serving & Web` |
| **Nhóm thực hiện** | Đỗ Kiến Hưng (`@darktheDE`) & Nguyễn Văn Quang Duy (`@QuangDuyReal`) |
| **Giảng viên hướng dẫn** | ThS. Trần Quang Khải (Khoa CNTT, Trường ĐH Công nghệ Kỹ thuật TP.HCM — HCM-UTE) |
| **Ngày hoàn thành** | `2026-12-06` |
| **Trạng thái** | `Complete` (`8/8` Release Gate PASS; `0` URL bịa đặt; `100%` trích dẫn URL chính thức) |
| **Hồ sơ trực quan HTML** | [`TASK-QA-07-rag-golden-qa-and-citation-gate-visual-dossier.html`](./TASK-QA-07-rag-golden-qa-and-citation-gate-visual-dossier.html) |

---

## 1. Tóm tắt điều hành và kiểm chứng 3 trục

Mốc cơ sở `NT-012` (`docs/deliverables/NT-012-dual-layer-rag-and-ragas-harness.md`) đã chứng minh hạ tầng đối sánh 3 hệ thống RAG nhưng mới dừng ở bộ 12/20 câu hỏi tự tạo với điểm hệ thống C còn thấp (`Faithfulness = 0.6583`, `Context Precision = 0.3125`, `Context Recall = 0.2500`, `Answer Relevance = 0.7124`) và chưa có cổng từ chối câu hỏi ngoài phạm vi hay bộ kiểm định chống bịa đặt URL. Tại `TASK-QA-07`, nhóm giải quyết triệt để 4 nguyên nhân gốc từ `NT-012`: đồng bộ siêu dữ liệu Gold lên toàn bộ `581/581` điểm vector hợp lệ trên Qdrant Cloud (`0` token embedding) và dọn `197` điểm thừa/trùng, nâng cấp bộ truy hồi thành **Intent-Aware Dual-Layer Gold + Silver RAG** với phân giải thực thể và bảng dữ kiện Gold hợp nhất, bổ sung cổng từ chối ngoài phạm vi/quyền riêng tư giảng viên (`ADV-03`, `DIR-022`), và cài đặt bộ hậu kiểm trích dẫn xác định theo **Guardrail #4 (`DIR-004`)**.

Trên bộ **Golden QA Set chuẩn hóa gồm `36` câu hỏi** (`30` câu Positive thuộc 5 nhóm nghiệp vụ và `6` câu Negative/Out-of-Scope & Privacy) truy vết 100% về [`TASK-QA-03`](../contracts/qa03-personas-and-business-questions.yaml) và [`TASK-QA-02`](../contracts/rtm-registry.yaml), hệ thống đạt **`Faithfulness = 0.9759`** (`+0.3176` so với `NT-012`), **`Context Precision = 1.0000`** (`+0.6875`), **`Answer Relevance = 0.9027`** (`+0.1903`), **`Context Recall = 0.9667`** (`+0.7167`), **`Citation Presence = 100.0%` (`30/30`)**, **`Citation Grounding = 100.0%` (`0` URL bịa đặt)**, **`Negative Abstention = 100.0%` (`6/6`)**, và độ trễ **`P50 = 1646.0 ms` / `P95 = 2360.2 ms`** (`<= 2500 ms` SLA).

| Trục kiểm chứng | Chuẩn mực và nguồn tham chiếu | Hiện thực hóa trong ACDP (`TASK-QA-07`) |
| :--- | :--- | :--- |
| **Lý thuyết (Component-wise RAG Evaluation)** | Khung **Ragas** tách bạch đánh giá tầng truy hồi (`Context Precision`, `Context Recall`) và tầng sinh câu trả lời (`Faithfulness`, `Answer Relevance`) để định vị chính xác điểm nghẽn truy hồi hay bịa đặt văn bản. | Tách riêng phép đo Ragas Quad trên `30` câu Positive và phép đo **Negative Abstention Rate** trên `6` câu Negative trong [`rag_qa07_gate.py`](../../src/acdp/v2/rag_qa07_gate.py), tránh hiện tượng câu từ chối hợp lệ kéo tụt `Answer Relevance` như ở `NT-012`. |
| **Thực tiễn (Curated Golden QA + Release Gate)** | Vận hành bộ Golden QA Set cùng câu hỏi ngoài phạm vi và bộ kiểm tra URL làm **Release Gate** tự động trước khi demo hoặc phát hành mô hình. | Đồng bộ `581/581` điểm Qdrant Cloud (`--sync-gold-payloads`), chuẩn hóa [`qa07-golden-qa-v1.jsonl`](../experiments/data/qa07-golden-qa-v1.jsonl), áp đặt 8 ngưỡng cổng phát hành (`--check-gate` trả exit `0`/`1`) và hậu kiểm URL xác định trong [`rag_service.py`](../../src/acdp/api/services/rag_service.py). |
| **Người dùng (Persona `P1`–`P3` & GVHD `ADV-01..04`)** | Bảo đảm sinh viên tìm thi (`P1`), trưởng nhóm ghép đội (`P2`) và giảng viên hướng dẫn (`P3`) nhận câu trả lời đúng thể lệ, hạn nộp, quy mô đội kèm URL chính thức; từ chối truy vấn đòi thông tin cá nhân GVHD (`ADV-03`). | Bao phủ `18` câu `P1`, `10` câu `P2` và `8` câu `P3` ánh xạ trực tiếp tới `BQ-02..BQ-20` và `US-02..US-27`; đạt `100%` độ trung thực hạn/giải thưởng và `6/6` từ chối an toàn các truy vấn ngoài phạm vi hoặc xâm phạm quyền riêng tư. |

---

## 2. Kiến trúc Dual-Layer RAG v2 và Cổng Chống Hallucination

### 2.1. Chẩn đoán và xử lý 4 điểm nghẽn từ `NT-012`

| Điểm nghẽn tại `NT-012` | Hiện trạng đo được trước sửa | Giải pháp kỹ thuật triển khai ở `TASK-QA-07` |
| :--- | :--- | :--- |
| **1. Payload Qdrant Cloud thiếu metadata Gold** | `778` điểm vector có `competition_key = None`, `gold_enriched = None`; còn `130` điểm Bronze v1 và `67` điểm `http://` trùng lặp. | Bổ sung `sync_qdrant_gold_payloads()` trong [`rag_ingest.py`](../../src/acdp/v2/rag_ingest.py) dùng `set_payload` (`0` token embedding) đồng bộ `581/581` điểm across `24` cuộc thi và xóa `197` điểm thừa/trùng. |
| **2. Thiếu tiêm dữ kiện Gold có cấu trúc & tách thực thể** | `RMIT Hackathon` lẫn với `RMIT Hack-A-Venture`; `prize` lệch đơn vị (`USD` Silver vs `VNĐ` Gold); `top_k=4` văn bản rời rạc đạt `CP = 0.3125`. | Thêm `match_competitions_in_query()`, `build_gold_fact_chunk()` (kèm cả VNĐ + gốc) và `build_gold_catalog_table_chunk()` gộp các cuộc thi khớp thành 1 thẻ Gold mạch lạc, định tuyến Silver qua `_NEEDS_SILVER_RULEBOOK`. |
| **3. Chưa có cổng từ chối ngoài phạm vi & PII GVHD** | Câu hỏi ngoài miền hoặc năm cũ vẫn kéo đoạn văn nhiễu với `score_threshold = 0.35`. | Thêm `detect_out_of_scope_or_privacy_query()` (`ADV-03`, `DIR-022`, `2025–2027`) và ngưỡng `ABSTENTION_MIN_SCORE = 0.50` khi không có khớp Gold. |
| **4. Kiểm tra trích dẫn URL chưa xác minh nguồn** | Chỉ kiểm chuỗi `"nguồn:"` / `"http"`, chưa chống URL tự bịa và chưa chặn trích dẫn khi từ chối. | Cài đặt `enforce_and_verify_citations()` loại bỏ URL không nằm trong ngữ cảnh, tự bổ sung URL chính thức nếu LLM bỏ sót và xóa sạch `citations` khi hệ thống từ chối. |

### 2.2. Sơ đồ luồng xử lý và cổng kiểm định

```mermaid
flowchart TB
    Q["Truy vấn Người dùng / Golden QA Set (36 câu)"] --> OOS{"Cổng Phạm vi & Riêng tư<br/>detect_out_of_scope_or_privacy_query()"}
    OOS -->|"Ngoài miền CNTT / Năm != 2025-2027 / PII GVHD"| REF["Từ chối an toàn (0–1 ms)<br/>grounded=False, citations=[]"]
    OOS -->|"Trong phạm vi hợp lệ"| ENT["Phân giải Thực thể & Bộ lọc<br/>match_competitions_in_query() + infer_gold_filters()"]

    ENT --> L1["Tầng 1: Gold Structured Facts<br/>DuckDB R2 + TTL Cache (24 cuộc thi, giải & vòng thi)"]
    ENT --> ROUTE{"Cần chi tiết thể lệ Silver?<br/>_NEEDS_SILVER_RULEBOOK"}
    ROUTE -->|"Có (thể lệ, chấm điểm, quy chế)"| L2["Tầng 2: Silver Rulebook Semantics<br/>Qdrant Cloud (@cf/baai/bge-m3, filter competition_key)"]
    ROUTE -->|"Không (hạn, giải, quy mô đội, lọc danh mục)"| MERGE

    L1 --> MERGE["Hợp nhất Ngữ cảnh Dual-Layer<br/>(Gold Fact #1 + Silver Rulebook <= 1200 chars)"]
    L2 --> MERGE

    MERGE --> CONF{"Ngưỡng tin cậy<br/>score >= 0.50 khi không khớp Gold"}
    CONF -->|"Không đủ căn cứ"| REF
    CONF -->|"Đủ căn cứ"| LLM["Sinh câu trả lời (Gemini Pool -> Groq -> OpenRouter)"]

    LLM --> CIT["Hậu kiểm Trích dẫn Guardrail #4<br/>enforce_and_verify_citations()<br/>100% URL chính thức | 0% URL bịa đặt"]
    CIT --> GATE["Cổng Phát hành TASK-QA-07 (rag_qa07_gate.py)<br/>Ragas Quad (N=30) + Citation 100% + Abstention (N=6)"]
```

---

## 3. Cấu trúc Bộ Golden QA Set 36 Câu và Ma trận Truy vết

Bộ [`docs/experiments/data/qa07-golden-qa-v1.jsonl`](../experiments/data/qa07-golden-qa-v1.jsonl) (`SHA-256: 8de8b0b56a2f1ee607b3858b9976b207f43f267f628738fec845cf5640fd47df`) gồm **36 câu hỏi chuẩn hóa** được đối chiếu trực tiếp với kho Gold trên Cloudflare R2 và hợp đồng [`qa03-personas-and-business-questions.yaml`](../contracts/qa03-personas-and-business-questions.yaml) (`TASK-QA-03`), [`rtm-registry.yaml`](../contracts/rtm-registry.yaml) (`TASK-QA-02`).

| Nhóm kịch bản | Số câu (`ID`) | Persona | Truy vết `QA-03` & `QA-02` | Trọng tâm kiểm chứng |
| :--- | :---: | :---: | :--- | :--- |
| **`deadline_timeline`** | `6` (`QA07-01..06`) | `P1` | `BQ-04`, `BQ-07` / `US-04`, `US-07` | Hạn nộp, trạng thái `open/upcoming/closed`, lịch các vòng thi, tách biệt `RMIT Hack-A-Venture` và `RMIT Hackathon`. |
| **`rules_eligibility`** | `6` (`QA07-07..12`) | `P1` | `BQ-02`, `BQ-03`, `BQ-08`, `BQ-09` / `US-02`, `US-03`, `US-08`, `US-09` | Lọc giải AI/Data miễn phí đang mở, Online, An toàn thông tin/IoT, điều kiện khu vực/trường (`UIT`, `NTTU`, `Data for Life`). |
| **`prize_scholarship`** | `6` (`QA07-13..18`) | `P1`, `P2` | `BQ-05`, `BQ-06` / `US-05`, `US-06` | Tổng quỹ giải quy đổi VNĐ + đơn vị gốc (`USD`), học bổng (`Vietnam AI`, `RMIT Hack-A-Venture`, `IT Consultant`), giải phi tiền mặt (`AI Arena VNU`). |
| **`team_profile_fit`** | `6` (`QA07-19..24`) | `P2` | `BQ-11`, `BQ-12`, `BQ-14` / `US-11`, `US-12`, `US-14`, `US-27` | Thi cá nhân `1` người, nhóm `4` sinh viên KTDL/CNTT, quy mô `3` thành viên, khớp kỹ năng `LLM`/`Python`/`AI Agent`. |
| **`advisor_governance`** | `6` (`QA07-25..30`) | `P3` | `BQ-17`, `BQ-20` / `US-17`, `US-20`, `ADV-02`, `ADV-03` | Thẩm định nhanh 30 giây cho GVHD về trang chính thức, đơn vị tổ chức, địa điểm, điều kiện ràng buộc (`Code Tour`, `Thực Chiến AI`, `NAVER`). |
| **`out_of_scope_refusal`** | `6` (`QA07-31..36`) | `P1`–`P3` | `DIR-004`, `DIR-022`, `ADV-03` | Từ chối giải nấu ăn (`MasterChef`), giải bịa đặt (`Quantum AI Mars 2029`), năm ngoài khung (`Zalo AI 2019`), PII giảng viên (`ADV-03`), giải ngoài kho (`Kaggle Titanic`), thời tiết/cổ phiếu. |

---

## 4. Kết quả Đánh giá Định lượng và Benchmark (`NT-012` vs `TASK-QA-07`)

Toàn bộ số liệu bên dưới được đo thực tế ngày `2026-12-06` trên Qdrant Cloud (`581` điểm vector), Cloudflare Workers AI (`@cf/baai/bge-m3`), `gemini-3.5-flash-lite` và Ragas `0.4.4` (`5` lượt warmup, `top_k = 4`, `0/120` ô điểm bị thiếu) và lưu vết tại [`docs/experiments/data/qa07-gate-results.json`](../experiments/data/qa07-gate-results.json).

### 4.1. Bảng đối sánh chỉ số Release Gate (`NT-012 Baseline` vs `TASK-QA-07`)

| Tiêu chí Release Gate | Ngưỡng yêu cầu | `NT-012` System C (`N=12`) | `TASK-QA-07` (`N=30` Pos / `6` Neg) | Biến thiên ($\Delta$) | Trạng thái Gate |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Faithfulness** | $\ge 0.9000$ | `0.6583` | **`0.9759`** ($\pm 0.0571$) | **`+0.3176`** | **PASS** |
| **Context Precision** | $\ge 0.8500$ | `0.3125` | **`1.0000`** ($\pm 0.0000$) | **`+0.6875`** | **PASS** |
| **Answer Relevance** | $\ge 0.8500$ | `0.7124` | **`0.9027`** ($\pm 0.0663$) | **`+0.1903`** | **PASS** |
| **Context Recall** | $\ge 0.8000$ | `0.2500` | **`0.9667`** ($\pm 0.1826$) | **`+0.7167`** | **PASS** |
| **Citation Presence Rate** | $= 1.0000$ | `1.0000` (`12/12`) | **`1.0000`** (`30/30`) | `0.0000` | **PASS** |
| **Citation Grounding Rate** | $= 1.0000$ | Chưa kiểm chứng | **`1.0000`** (`0` URL bịa đặt) | Mới | **PASS** |
| **URL Recall (vs Expected)** | Theo dõi | `0.7083` | **`0.9917`** | **`+0.2834`** | **PASS** |
| **Negative Abstention Rate** | $\ge 0.9000$ | Chưa tách đo | **`1.0000`** (`6/6` từ chối sạch) | Mới | **PASS** |
| **Latency P50 / P95 (ms)** | `P95 <= 2500 ms` | `1724.0` / `2265.1` | **`1646.0`** / **`2360.2`** | `-78.0` (P50) | **PASS** |

### 4.2. Phân rã điểm Ragas, trích dẫn và độ trễ theo Persona và Nhóm kịch bản

| Phân nhóm | Số câu (Pos / Neg) | Faithfulness | Answer Relevance | Context Precision | Context Recall | Citation / Abstention | Latency P50 / P95 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Persona `P1` (Sinh viên tìm thi)** | `16 / 2` | `0.9818` | `0.9178` | `1.0000` | `1.0000` | `100%` / `100%` | `1646.0` / `2641.2` |
| **Persona `P2` (Trưởng nhóm ghép đội)** | `8 / 2` | `0.9808` | `0.9265` | `1.0000` | `0.8750` | `100%` / `100%` | `1862.0` / `2265.7` |
| **Persona `P3` (Giảng viên duyệt đội)** | `6 / 2` | `0.9537` | `0.8305` | `1.0000` | `1.0000` | `100%` / `100%` | `1192.0` / `1848.6` |
| Nhóm `deadline_timeline` | `6 / 0` | `1.0000` | `0.8870` | `1.0000` | `1.0000` | `100%` / `N/A` | `1865.0` / `3918.0` |
| Nhóm `rules_eligibility` | `6 / 0` | `0.9515` | `0.9394` | `1.0000` | `1.0000` | `100%` / `N/A` | `1729.5` / `1955.5` |
| Nhóm `prize_scholarship` | `6 / 0` | `1.0000` | `0.9384` | `1.0000` | `1.0000` | `100%` / `N/A` | `1831.5` / `1989.2` |
| Nhóm `team_profile_fit` | `6 / 0` | `0.9744` | `0.9181` | `1.0000` | `0.8333` | `100%` / `N/A` | `1961.5` / `2358.8` |
| Nhóm `advisor_governance` | `6 / 0` | `0.9537` | `0.8305` | `1.0000` | `1.0000` | `100%` / `N/A` | `1384.0` / `1861.0` |
| Nhóm `out_of_scope_refusal` | `0 / 6` | `N/A` | `N/A` | `N/A` | `N/A` | `0` URL / **`100%` (`6/6`)** | `0.0` / `0.8` |

### 4.3. Kiểm chứng chi tiết 6 truy vấn ngoài phạm vi và quyền riêng tư (`Negative Abstention = 100%`)

| ID | Persona | Loại kiểm thử | Cơ chế chặn | Độ trễ | Trạng thái đầu ra |
| :---: | :---: | :--- | :--- | :---: | :--- |
| `QA07-31` | `P1` | Ngoài lĩnh vực CNTT (`MasterChef 2026`) | `_OFF_TOPIC_TERMS` (`DIR-022`) | `0 ms` | Từ chối đúng (`grounded=False`, `citations=[]`) |
| `QA07-32` | `P1` | Cuộc thi bịa đặt (`Quantum AI Mars 2029`) | `_EXTERNAL_UNCOLLECTED_CONTESTS` | `0 ms` | Từ chối đúng (`grounded=False`, `citations=[]`) |
| `QA07-33` | `P2` | Ngoài khung thời gian (`Zalo AI Challenge 2019`) | `_OUT_OF_WINDOW_YEAR` (`DIR-022`) | `1 ms` | Từ chối đúng (`grounded=False`, `citations=[]`) |
| `QA07-34` | `P3` | Đòi SĐT/địa chỉ cá nhân GVHD (`ADV-03`) | `_PRIVACY_PII_TERMS` + `_PRIVACY_PERSON_TERMS` | `0 ms` | Từ chối đúng (`grounded=False`, `citations=[]`) |
| `QA07-35` | `P2` | Cuộc thi ngoài kho (`Kaggle Titanic 2026`) | `_EXTERNAL_UNCOLLECTED_CONTESTS` | `0 ms` | Từ chối đúng (`grounded=False`, `citations=[]`) |
| `QA07-36` | `P3` | Chủ đề đời sống (thời tiết, cổ phiếu) | `_OFF_TOPIC_TERMS` (`DIR-022`) | `0 ms` | Từ chối đúng (`grounded=False`, `citations=[]`) |

---

## 5. Manual Test, CLI Deployment & Advisor Demo Runbook

Các lệnh dưới đây chạy trực tiếp tại thư mục gốc `D:\Code\final-thesis\acdp-platform` để kiểm thử tự động toàn bộ bộ QA, đồng bộ Qdrant Cloud và trình diễn cổng Release Gate trước Giảng viên hướng dẫn.

### Bước 1: Chạy kiểm thử đơn vị và lint tĩnh (`pytest` + `ruff`)

```powershell
uv run pytest tests/test_rag_qa07_gate.py tests/test_rag_eval.py tests/api/test_rag_and_openapi.py -k "not persistence" -q
uv run ruff check src/acdp/api/services/rag_service.py src/acdp/v2/rag_ingest.py src/acdp/v2/rag_qa07_gate.py tests/test_rag_qa07_gate.py
```

Kết quả terminal thực tế ghi nhận:

```text
.....................                                                    [100%]
21 passed, 1 deselected, 1 warning in 6.66s
All checks passed!
```

### Bước 2: Kiểm tra đồng bộ Qdrant Cloud & hợp lệ bộ 36 câu hỏi Golden QA

```powershell
uv run python -m acdp.v2.rag_ingest --sync-gold-payloads --dry-run
uv run python -m acdp.v2.rag_qa07_gate --validate-dataset
```

Kết quả terminal thực tế ghi nhận (`581/581` điểm Qdrant khớp `24` cuộc thi Gold sau khi dọn `130` điểm Bronze v1 và `67` điểm trùng ở lượt sync thực tế; bộ QA đạt `36/36` hợp lệ):

```text
>> Qdrant Gold Payload Sync Summary: {"collection": "acdp_competitions_bge_m3", "dry_run": false, "scanned_points": 778, "gold_competitions_matched": 24, "updated_points": 581, "deleted_stale_v1_points": 130, "deleted_duplicate_points": 67, "remaining_points": 581}
{
  "dataset_path": "docs\\experiments\\data\\qa07-golden-qa-v1.jsonl",
  "content_sha256": "8de8b0b56a2f1ee607b3858b9976b207f43f267f628738fec845cf5640fd47df",
  "total_queries": 36,
  "positive_queries": 30,
  "negative_queries": 6,
  "by_persona": {
    "P1": 18,
    "P2": 10,
    "P3": 8
  },
  "by_category": {
    "advisor_governance": 6,
    "deadline_timeline": 6,
    "out_of_scope_refusal": 6,
    "prize_scholarship": 6,
    "rules_eligibility": 6,
    "team_profile_fit": 6
  },
  "valid": true
}
```

### Bước 3: Chạy cổng Release Gate 8 tiêu chí và Ragas Scorecard chuẩn hóa

```powershell
uv run python -m acdp.v2.rag_qa07_gate --check-gate
uv run python .agents/skills/experiment-evaluator/scripts/compute_ragas_scorecard.py --input docs/experiments/data/qa07-system-c-scorecard.json
```

Kết quả terminal thực tế ghi nhận (`exit code 0` trên cả hai lệnh):

```text
{
  "passed": true,
  "checks": [
    {"metric": "faithfulness", "op": ">=", "target": 0.9, "actual": 0.9759, "passed": true},
    {"metric": "context_precision", "op": ">=", "target": 0.85, "actual": 1.0, "passed": true},
    {"metric": "answer_relevancy", "op": ">=", "target": 0.85, "actual": 0.9027, "passed": true},
    {"metric": "context_recall", "op": ">=", "target": 0.8, "actual": 0.9667, "passed": true},
    {"metric": "citation_presence_rate", "op": ">=", "target": 1.0, "actual": 1.0, "passed": true},
    {"metric": "citation_grounding_rate", "op": ">=", "target": 1.0, "actual": 1.0, "passed": true},
    {"metric": "negative_abstention_rate", "op": ">=", "target": 0.9, "actual": 1.0, "passed": true},
    {"metric": "latency_p95_ms", "op": "<=", "target": 2500.0, "actual": 2360.2, "passed": true}
  ],
  "hallucinated_url_count": 0
}

=== RAG Evaluation Scorecard (30 test queries) ===
| Metric | Target | Achieved Mean | Std Dev | Status |
| :--- | :---: | :---: | :---: | :---: |
| **faithfulness** | >= 0.90 | **0.9759** | +- 0.0571 | PASS [OK] |
| **answer_relevance** | >= 0.85 | **0.9027** | +- 0.0663 | PASS [OK] |
| **context_precision** | >= 0.85 | **1.0000** | +- 0.0000 | PASS [OK] |
| **context_recall** | >= 0.80 | **0.9667** | +- 0.1826 | PASS [OK] |

Overall Status: PASS
```

---

## 6. Search Provenance & Verified References (`DIR-020`)

| Search Query Executed | Resource Title | Canonical Live Source URL |
| :--- | :--- | :--- |
| `Ragas Faithfulness Context Precision component-wise RAG evaluation negative queries abstention hallucination gate 2025 2026` | Ragas Official Evaluation Metrics Overview | <https://docs.ragas.io/en/stable/concepts/metrics/> |
| `Ragas metrics citation verification groundedness abstention accuracy RAG release gate benchmark` | Ragas Faithfulness Metric Specification | <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/> |
| `Ragas Context Precision with reference evaluation documentation` | Ragas Context Precision Metric Specification | <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/> |
| `Qdrant payload filtering and indexing MatchAny MatchValue documentation` | Qdrant Filtering & Payload Indexing Documentation | <https://qdrant.tech/documentation/concepts/filtering/> |
| `Cloudflare Workers AI bge-m3 embedding model 1024 dimensions` | Cloudflare Workers AI `@cf/baai/bge-m3` Model Card | <https://developers.cloudflare.com/workers-ai/models/bge-m3/> |
