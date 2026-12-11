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

## Bổ sung 11/12: error cũ, operation đang chạy và blue-green pause

Ở Alloy, repo-server mới đã Ready nhưng controller/Redis/server còn bị ảnh hưởng bởi node 1a. `pending-run` và `status-run` sau đó cùng khớp marker, phase Running và reconciledAt mới. Điều đó chứng minh operation mới đã được nhận; không dùng message ComparisonError cũ để khẳng định controller chưa nhận lệnh. Ngược lại, endpoint Ready cũng chưa chứng minh sync đã xong.

~~~bash
k -n argocd get application platform-alloy-dev \
  -o jsonpath='pending={.operation.info}{"\n"}status={.status.operationState.operation.info}{"\n"}phase={.status.operationState.phase}{"\n"}finished={.status.operationState.finishedAt}{"\n"}reconciled={.status.reconciledAt}{"\n"}conditions={.status.conditions}{"\n"}'
k -n monitoring get service monitoring-alloy \
  -o 'custom-columns=NAME:.metadata.name,PORTS:.spec.ports[*].port'
~~~

Sau khi khôi phục đủ dependencies, Alloy Synced/Healthy/Succeeded và Service mới có12345/4317/4318. Kiểm tài nguyên thật giúp phân biệt trạng thái Healthy của workload cũ với cấu hình mong muốn chưa được áp dụng.

Ở release app mới, `Synced/Suspended`, operation Succeeded và Rollout Paused/BlueGreenPause là trạng thái chờ manual promote có chủ đích. Sau smoke preview rồi promote, năm Rollout Healthy và app Synced/Healthy. Không retry sync hoặc sửa health customization chỉ để che pause bình thường.

## Gợi ý trả lời phỏng vấn

> Em từng thấy tài nguyên Healthy nhưng phase vẫn Failed. Em phát hiện đây là kết quả lần sync cũ nên bổ sung run ID và đối chiếu đúng operation mới. Cách này tránh cả báo lỗi nhầm lẫn báo thành công từ kết quả cũ.

## Bằng chứng / nơi đối chiếu

[Nhật ký monitoring](../monitoring-dev.md); [script có bootstrap-run](../../scripts/deploy-monitoring-dev.sh).

[Quay lại danh mục](README.md)
