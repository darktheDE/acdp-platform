# TASK-DOC-03: Đối chiếu sai lệch trong báo cáo TLCN

Task `TASK-DOC-03` thuộc Cycle 08, TLCN (Phase 1). Ngày kiểm tra: 2026-12-10. Đầu ra chính: [`FINAL-REPORT.MD`](../../FINAL-REPORT.MD).

## 1. Kết quả

Báo cáo chính đã được đối chiếu với mã nguồn và dữ liệu kiểm toán. Sáu nhóm sai lệch cần sửa văn bản; mục Prefect v2 đã đúng trước đợt rà soát này và được xác nhận lại. Phạm vi chỉ gồm bảy mục đã nêu trong kế hoạch đóng TLCN; báo cáo toàn văn và các đầu việc `TASK-DOC-01/04/05` tiếp tục thuộc `NT-021`.

## 2. Bảng đối chiếu

| Mục | Trạng thái ban đầu | Giá trị trong báo cáo sau đối chiếu | Bằng chứng |
| :--- | :--- | :--- | :--- |
| Gold | Sai 6/2/1 | 4 chiều, 3 sự kiện, 2 cầu nối | `src/acdp/v2/gold_star_schema.py`; Hình 2.6 |
| RTM | Sai 26/30/266 | 27 stories, 40 routes, 293 cột; 37 thao tác trong OpenAPI | `docs/experiments/data/qa02-rtm-audit-report.json`; `openapi.json` |
| OLTP | Sai tên hai bảng | `saved_competitions`, `competition_teams` | `src/acdp/api/db/models.py` |
| Cây thư mục | Sai ba đường dẫn | `apps/web/app/`, `acdp-silver-competition.odcs.yaml`, `tests/` | Cây tệp trong repo |
| Backup | Sai tiền tố R2 | `backups/oltp/` | `.github/workflows/keep-alive.yml` |
| DuckDB | Lời văn `read_only=True` trái đoạn mã | Kết nối `:memory:` tạo view hoặc bảng nội bộ, đọc Parquet từ R2 | `src/acdp/api/db/duckdb_client.py` |
| Prefect | Đã sửa ở phiên trước | Đường dẫn `src/acdp/v2/flow/medallion_pipeline.py`, năm tác vụ | Mã nguồn luồng v2; đoạn 3.8.1 |

Số `293` là tổng cột được kiểm toán, gồm cả cột đang dùng, dự kiến và giữ lại để quản trị; không đồng nghĩa 293 cột đều đang phục vụ giao diện. `40` là số routes FastAPI trong RTM, còn `37` là số thao tác đọc trực tiếp từ `openapi.json`.

## 3. Benchmarks & quantitative evidence

| Chỉ số | Kết quả đo | Cách kiểm tra |
| :--- | ---: | :--- |
| Nhóm đối chiếu trong kế hoạch | 7/7 | Đối chiếu từng hàng bảng trên |
| Phép kiểm tĩnh trên báo cáo | 8/8 PASS | PowerShell đọc báo cáo, JSON RTM và OpenAPI |
| User stories / routes / cột RTM | 27 / 40 / 293 | JSON kiểm toán QA-02 |
| Thao tác OpenAPI | 37 | Đếm HTTP methods trong `openapi.json` |
| Tác vụ Prefect v2 | 5 | Đếm decorator `@task` trong luồng v2 |

## 4. Manual test & advisor demo runbook

Mở [visual dossier](./TASK-DOC-03-report-consistency-visual-dossier.html), xem bảng đối chiếu và chạy phép kiểm tĩnh dưới đây trong PowerShell tại gốc repo. Phép kiểm hồi quy Python nằm tại [`tests/test_doc03_report_consistency.py`](../../tests/test_doc03_report_consistency.py).

```powershell
$r = Get-Content -Raw FINAL-REPORT.MD
$a = Get-Content -Raw docs/experiments/data/qa02-rtm-audit-report.json | ConvertFrom-Json
$r.Contains("$($a.total_user_stories) kịch bản người dùng") -and $r.Contains("$($a.metrics.api_endpoints_total) tuyến FastAPI") -and $r.Contains("$($a.metrics.total_columns_audited) cột")
```

Captured output:

```text
True
```

Chạy bộ kiểm hồi quy:

```powershell
uv run pytest tests/test_doc03_report_consistency.py -q
```

Captured output:

```text
...                                                                      [100%]
3 passed in 0.08s
```

Kiểm tra gói bàn giao và tính nhất quán tài liệu:

```powershell
uv run python .agents/skills/standard-delivery-gate/scripts/check_delivery_package.py --task-id TASK-DOC-03
uv run python .agents/skills/doc-decision-sync/scripts/audit_doc_drift.py --strict
```

Captured output (dòng tổng kết của hai lệnh):

```text
Summary: 7 passed, 0 failed. Status: PASS
Summary: 0 violation(s) found. Status: CLEAN
```

Kiểm tra liên kết của tài liệu đạt `2/2 HEALTHY (200 OK)`, `0 BROKEN`; visual dossier đạt `PASS` và kiểm tra anti-slop ghi `Violations: 0`. Kiểm tra định dạng toàn văn hiện báo 9 mục tiền ngôn chưa có, thuộc `TASK-DOC-04`; không tính các mục này là lỗi của `TASK-DOC-03`.

## 5. Search Provenance & References

| Truy vấn đã thực hiện | Mục đích | URL nguồn |
| :--- | :--- | :--- |
| `site:duckdb.org/docs/stable/data/parquet/overview read_parquet remote files` | Xác nhận cách DuckDB đọc Parquet bằng `read_parquet` | https://duckdb.org/docs/stable/data/parquet/overview |
| `site:docs.python.org/3/library/sqlite3.html read only database URI mode ro documentation` | Đối chiếu khái niệm chỉ đọc; không dùng làm bằng chứng cho DuckDB | https://docs.python.org/3/library/sqlite3.html |

Các con số và đường dẫn ACDP lấy từ mã nguồn, JSON kiểm toán và workflow nội bộ nêu trong Bảng đối chiếu.
