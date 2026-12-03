# 11. Application Synced/Healthy nhưng operation vẫn Failed/Error

- **Nhóm:** Kubernetes và Argo CD.
- **Trạng thái:** Đã xử lý cách quan sát và retry.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Sau phục hồi monitoring, Sync Synced/Health Healthy nhưng PHASE Failed; ở Alloy cũng từng còn MESSAGE lỗi quyền repo của lần sync cũ trong khi conditions hiện tại đã rỗng.

## Nguyên nhân và mức độ chắc chắn

operationState ghi kết quả của một operation cụ thể trong quá khứ. Health/sync hiện tại có thể đã cập nhật sau đó; đọc mỗi phase hoặc đợi Succeeded không gắn operation có thể lấy nhầm kết quả cũ.

## Cách debug và khắc phục đã thực hiện

1. Đọc status.conditions hiện tại, finishedAt và kết quả từng resource của operation.
2. Xử lý lỗi thực tế trước; không retry khi dependency vẫn chết.
3. Gắn run ID vào operation.info khi yêu cầu sync mới.
4. Chờ status.operationState.operation.info khớp run ID trước, rồi mới đánh giá phase, health và tài nguyên.

## Kết quả đã xác minh và giới hạn

Monitoring cuối cùng Synced/Healthy/Succeeded bằng một full sync mới. Alloy/Tempo được hướng dẫn dùng marker để phân biệt các lần retry.

## Bài học và cách phòng ngừa

Một wait theo phase đơn thuần không gắn được kết quả với thao tác vừa thực hiện. Health Healthy cũng không xóa lịch sử operation Failed.

## Gợi ý trả lời phỏng vấn

> Em từng thấy tài nguyên Healthy nhưng phase vẫn Failed. Em phát hiện đây là kết quả lần sync cũ nên bổ sung run ID và đối chiếu đúng operation mới. Cách này tránh cả báo lỗi nhầm lẫn báo thành công từ kết quả cũ.

## Bằng chứng / nơi đối chiếu

[Nhật ký monitoring](../monitoring-dev.md); [script có bootstrap-run](../../scripts/deploy-monitoring-dev.sh).

[Quay lại danh mục](README.md)
