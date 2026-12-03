# 06. GitHub webhook nhận HTTP 400 vì HMAC verification failed

- **Nhóm:** Kubernetes và Argo CD.
- **Trạng thái:** Đã khắc phục và nghiệm thu delivery.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

GitHub Recent Deliveries báo HTTP 400, body `Webhook processing failed`; log argocd-server ghi `GitHub webhook HMAC verification failed`.

## Nguyên nhân và mức độ chắc chắn

Chữ ký request không xác thực được bằng shared secret Argo CD đang dùng. Sau khi đồng bộ secret, delivery mới thành công; lịch sử không đủ để xác định thao tác nhập sai cụ thể là khoảng trắng, giá trị hay encoding.

## Cách debug và khắc phục đã thực hiện

1. Đọc response GitHub và log Argo CD để xác nhận request đã tới server.
2. Đối chiếu secret webhook trong GitHub Settings với giá trị quản lý qua key `webhook.github.secret` của argocd-secret; nhập cùng chuỗi nguyên bản, không nhầm với base64 của Kubernetes.
3. Thử request ký có kiểm soát để kiểm tra endpoint, sau đó lưu cấu hình webhook đúng và kiểm tra delivery mới.
4. Giữ kiểm tra HMAC; không tắt shared secret để lấy HTTP 200.

## Kết quả đã xác minh và giới hạn

Request ký kiểm soát nhận HTTP 200; GitHub ping mới và webhook push được người vận hành xác nhận thành công. Chỉ ping 200 chưa đủ chứng minh đã auto-deploy một release.

## Bài học và cách phòng ngừa

Tách lỗi đường mạng/TLS/routing khỏi xác thực payload. Không gửi webhook secret lên chat hoặc lưu vào repo.

## Gợi ý trả lời phỏng vấn

> Webhook của em trả 400. Log Argo CD chỉ rõ HMAC failed nên em tập trung vào shared secret thay vì sửa ingress. Em đồng bộ lại secret ở hai phía và kiểm tra delivery mới thành công, vẫn giữ xác thực chữ ký.

## Bằng chứng / nơi đối chiếu

Output GitHub Deliveries và argocd-server trong lịch sử phiên làm việc; [kế hoạch webhook](../ke-hoach-dev-checkov-argocd-webhook.md).

[Quay lại danh mục](README.md)
