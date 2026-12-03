# 14. postservice kẹt Init:0/1 do tải image chậm

- **Nhóm:** Kubernetes và AWS.
- **Trạng thái:** Workload đã phục hồi; nguyên nhân mạng cụ thể chưa được chốt.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Postservice Degraded/ProgressDeadlineExceeded; Pod Init:0/1, init rds-truststore chưa có container ID. Events liên tục Pulling; containerd ghi context canceled.

## Nguyên nhân và mức độ chắc chắn

Image chưa tải/unpack xong nên init chưa được chạy. Curl range từ worker chỉ nhận khoảng 252KB/20s hoặc 0 byte rồi timeout, cho thấy vấn đề tải dữ liệu. Đĩa khi kiểm còn 11Gi; chưa có bằng chứng init script, truststore hay DB gây lỗi này.

## Cách debug và khắc phục đã thực hiện

1. Đọc state và container ID của init, Events rồi journal containerd.
2. Kiểm tra dung lượng, content đang ingest và tốc độ range download để phân biệt tải chậm với image auth/digest không tồn tại.
3. Quan sát MTU/TCP nhưng không kết luận MTU là nguyên nhân chỉ từ MTU 9001.
4. Theo dõi đến khi pull hoàn tất và chờ readiness; sau đó lưu cấu hình kubelet parallel pulls giới hạn 2 cho node mới.

## Kết quả đã xác minh và giới hạn

Pod postservice Ready, năm Rollout Healthy và BlogApp Synced/Healthy. Parallel pulls giúp tránh nhiều image xếp hàng tuần tự; không có bằng chứng nó sửa được tốc độ mạng của một layer. Chưa chốt CDN/NAT/MTU là root cause.

## Bài học và cách phòng ngừa

Init:0/1 không đồng nghĩa code init đã lỗi. Cấu hình ConfigMap kubelet cho node mới không tự cập nhật mọi kubelet đang chạy.

## Gợi ý trả lời phỏng vấn

> Khi postservice kẹt init, em kiểm tra thấy init chưa hề có container ID mà đang chờ pull image. Em đo tốc độ tải và đọc containerd thay vì sửa migration hay DB. Sau khi image về đủ, Pod và Rollout Healthy; em ghi riêng phần tối ưu parallel pulls, không gọi đó là bản vá root cause mạng.

## Bằng chứng / nơi đối chiếu

Output containerd/curl/Pod trong lịch sử phiên làm việc; playbook25-kubelet-config ở repo infra.

[Quay lại danh mục](README.md)
