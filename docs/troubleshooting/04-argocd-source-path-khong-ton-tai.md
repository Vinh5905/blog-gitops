# 04. Argo CD ComparisonError do source.path không tồn tại

- **Nhóm:** Secrets và CMP.
- **Trạng thái:** Kiểm thử âm đã đạt.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Application thử nghiệm trỏ `environments/dev-does-not-exist` báo `app path does not exist`, Sync `Unknown`, dù Health có thể vẫn `Healthy`.

## Nguyên nhân và mức độ chắc chắn

Đường dẫn được cấu hình không tồn tại trong Git tại target revision. Health của cây tài nguyên không thay thế kết quả đọc source.

## Cách debug và khắc phục đã thực hiện

1. Đọc `status.conditions`, chú ý `ComparisonError`.
2. Đối chiếu repo, revision và đường dẫn thay vì tăng timeout.
3. Trong bài test, dùng Application riêng, pin revision smoke test và không yêu cầu deploy workload.
4. Sau nghiệm thu, xóa Application thử; với cấu hình thật phải sửa source.path về đường dẫn có trong commit.

## Kết quả đã xác minh và giới hạn

Argo CD báo đúng lỗi đường dẫn. Output Health Healthy không bị hiểu nhầm là đã triển khai thành công.

## Bài học và cách phòng ngừa

Sync status, health và operation phase là ba góc nhìn khác nhau. Luôn đọc conditions khi target state chưa tạo được.

## Gợi ý trả lời phỏng vấn

> Em gặp trường hợp Application Healthy nhưng Sync Unknown. Khi đọc conditions, em thấy source.path không tồn tại. Từ đó em không đánh giá GitOps chỉ qua một cột Healthy mà kiểm cả revision, sync và lỗi generate manifest.

## Bằng chứng / nơi đối chiếu

[Test source.path](../cmp-test-cases.md).

[Quay lại danh mục](README.md)
