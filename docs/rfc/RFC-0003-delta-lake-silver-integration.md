# RFC-0003 — Quản lý phiên bản Silver bằng Delta Lake

- **Status**: Draft
- **Author(s)**: Nhóm ACDP, bản dự thảo để Hưng và Duy phản biện
- **Created Date**: 2026-12-13
- **Target Component**: Lakehouse, pipeline v2, Cycle 11 (TLCN)

## 1. Vấn đề

Khi ban tổ chức đổi hạn đăng ký, nhóm cần tái dựng Gold từ dữ liệu trước và sau thay đổi. Hiện [flow v2](../../src/acdp/v2/flow/medallion_pipeline.py) truyền danh sách Competition trong bộ nhớ. Manifest ghi dấu lần chạy, còn ba Parquet Silver dùng tên cố định. Các tệp này không cung cấp phiên bản giao dịch chung cho cuộc thi, giải thưởng và giai đoạn.

[NT-018](../deliverables/NT-018-bronze-storage-and-table-format-evaluation.md) đề xuất Delta ở Bronze. Git ghi nhận mã ghi Delta tại 514b9b7, gỡ mã tại b345123 và gỡ dependency tại 758d8ab. Lịch sử này chưa xác định lý do gỡ. Đề xuất mới giữ HTML Bronze để tái xử lý và đặt phiên bản ở Silver, nơi nhóm có khóa nghiệp vụ và dữ liệu đã kiểm tra.

## 2. Thiết kế đề xuất

1. Đọc Silver JSON theo phạm vi ngày đã chọn, kiểm tra Pydantic và Data Contracts. Dùng cùng cách tạo competition_key từ URL chuẩn và mùa giải như luồng Gold. Gộp khóa trùng có nội dung giống nhau, dừng batch khi cùng khóa có nội dung xung đột.
2. Ghi một bảng không phân vùng tại `s3://<bucket>/silver/delta/competitions/`. Mỗi hàng chứa cả danh sách giải và giai đoạn. Tính SHA-256 trên JSON nghiệp vụ chuẩn hóa, sắp khóa, giữ thứ tự danh sách, loại thông tin vận hành như run_id và thời điểm nạp. Chỉ thêm cột nullable đã duyệt.
3. Một writer thực hiện MERGE theo khóa, thêm mới, cập nhật khi hash đổi và giữ nguyên khóa vắng mặt. Không commit lại batch không đổi. Dừng nếu backend không bảo đảm tạo log có điều kiện. Cấm unsafe rename, ghi đè log và VACUUM tự động.
4. Ghi delta_table_uri, delta_version, run_id, checksum và số insert/update/unchanged vào manifest. Checksum snapshot tính trên các cặp khóa và hash đã sắp theo khóa. Khi retry sau commit, kiểm tra phiên bản và checksum trước khi ghi tiếp.
5. Trong chế độ delta, Prefect và CLI đọc đúng phiên bản qua delta-rs và PyArrow, kiểm tra checksum rồi dựng lại Competition. Xuất ba Parquet Silver tương thích và dựng 9 bảng lõi, 6 mart bằng DuckDB từ cùng snapshot. Dừng trước khi công bố Gold nếu đọc lỗi hoặc checksum lệch.

## 3. Ảnh hưởng

Chỉ thêm deltalake vào nhóm pipeline sau khi thử Python 3.13, PyArrow và DuckDB. Không thêm Spark, JVM hoặc dịch vụ catalog. Giữ nguyên API, giao diện, PostgreSQL, Qdrant và tên 15 Parquet Gold. ACID giới hạn ở bảng Delta. Các tệp xuất riêng không cùng transaction. Khi lỗi xuất, đánh dấu lần chạy thất bại, tái xuất từ phiên bản đã ghi và kiểm tra đủ tệp trước khi xác nhận thành công.

## 4. Phương án và đánh đổi

| Phương án | Lợi ích cho ACDP | Phần việc hoặc rủi ro |
|---|---|---|
| Parquet hiện tại | Giữ nguyên vận hành TLCN | Cần tự quản lý snapshot, công bố phiên bản và phục hồi |
| Delta qua delta-rs | MERGE và truy vấn theo phiên bản trong Python | Phải kiểm chứng commit R2, kiểu lồng nhau và chi phí giữ lịch sử |
| Iceberg với R2 Data Catalog | Snapshot qua catalog, phù hợp khi nhiều engine cần đọc | Cần tích hợp catalog, quyền truy cập và quy trình commit |
| DuckLake với PostgreSQL | Tận dụng DuckDB và metadata SQL | Phải quản trị catalog, kết nối và sao lưu metadata |

[RFC-0002](./RFC-0002-kltn-scale-evolution-triggers.md) vẫn là Draft. Nếu duyệt RFC này, cập nhật T1 để xem xét lại Iceberg/DuckLake theo nhu cầu KLTN. TASK-GLD-03 giữ SCD Type 2 và CDC cho email, TASK-DQ-12 giữ tải tăng dần toàn pipeline. Chưa đưa UniForm, XTable hay Delta Gold vào TLCN.

## 5. Migration, kiểm chứng và rollback

- **parquet** là mặc định. Chụp baseline từ tập JSON được chọn, lưu danh sách khóa, checksum và các đầu ra đối chứng. Giữ nguyên dữ liệu cũ. Chỉ tạo snapshot đầu tiên từ bản ghi hợp lệ, báo riêng nguồn lỗi, không suy diễn lịch sử.
- **dual** giữ Gold chính theo luồng cũ. Dùng prefix thử nghiệm riêng cho xuất đối chứng. Đối soát 100% khóa và nội dung đầu vào. Với batch thiếu nguồn, baseline đầy đủ bằng snapshot trước cập nhật các khóa có mặt trong batch. Báo riêng khóa giữ lại. So sánh cả 15 đầu ra trên cùng tập đầu vào, không bỏ qua chênh lệch chưa giải thích.
- **delta** chỉ bật sau ba lần dual liên tiếp đạt đối soát, kiểm thử phục hồi và API thành công. Khi cần rollback, dừng writer, giữ log và JSON, xuất lại snapshot tốt đã xác nhận thành đầu vào tương thích cho luồng cũ, kiểm tra khóa, hash và 15 đầu ra rồi chọn parquet. Không dùng batch ngày gần nhất nếu thiếu khóa.
- CLI đề xuất gồm `history`, `inspect --version N`, `compare --from-version A --to-version B`, `restore --version N --dry-run`. Khi phục hồi thật, yêu cầu xác nhận phiên bản đích, kiểm tra head chưa đổi, tạo commit mới và tái dựng Gold. Giữ các tệp cần thiết cho lịch sử. Chỉ đánh giá OPTIMIZE khi đo được vấn đề nhiều tệp nhỏ.

## 6. Phê duyệt và nghiệm thu

- [x] Đăng ký [Cycle 11](../tasks/active-sprint.md) và các phụ thuộc.
- [ ] Hưng và Duy phản biện, ghi nhận ý kiến GVHD theo [quy trình RFC](./PROCESS.md), lưu bằng chứng và ngày quyết định của hai tác giả.
- [ ] Sau khi Approved, ban hành ADR, cập nhật SPEC-0001, SPEC-0002, SPEC-0003 và đồng bộ tài liệu trước TASK-DLT-02.
- [ ] TASK-DLT-02 đến 06 kiểm chứng [conditional writes trên R2](https://developers.cloudflare.com/r2/api/s3/conditional-operations/) bằng hai ghi cạnh tranh cùng phiên bản trên prefix cách ly, mô phỏng lỗi trước commit, kiểm tra log không bị ghi đè và snapshot cũ đọc được. Kiểm thử sai schema, retry, MERGE và Time Travel.
- [ ] TASK-DLT-07 so sánh Parquet và Delta trên tập thật và 100, 1.000, 10.000 cuộc thi mô phỏng. Cùng máy và đầu vào, đo thời gian đọc, ghi, cập nhật 10%, RAM đỉnh, byte metadata và số request R2. Lưu kết quả thô, kiểm thử API và rollback.
- [ ] TASK-DLT-08 demo đổi deadline, so sánh hai phiên bản và dựng lại Gold cũ. Đồng bộ báo cáo, runbook và bằng chứng DIR-024 trước khi chuyển RFC sang Implemented.
