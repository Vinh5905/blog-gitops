# 07. Application Progressing vì Ingress chưa có status endpoint

- **Nhóm:** Kubernetes và Argo CD.
- **Trạng thái:** Đã khắc phục.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

BlogApp Synced nhưng Health Progressing trong khi năm Rollout Healthy và migration Jobs Complete. Ingress có `status.loadBalancer: {}`.

## Nguyên nhân và mức độ chắc chắn

Traefik chạy NodePort phía sau ALB nên Ingress chưa được publish endpoint trong status. Tài nguyên ứng dụng và trạng thái Ingress bị đánh giá ở các lớp khác nhau.

## Cách debug và khắc phục đã thực hiện

1. Đối chiếu Rollout, Jobs và YAML Ingress để cô lập resource giữ health Progressing.
2. Sửa values Traefik: `providers.kubernetesIngress.publishedService.enabled: false` và `ingressEndpoint.hostname: dev.blogapp.todicode.tech`.
3. Merge rồi sync root/child ingress theo ownership.
4. Đọc trực tiếp `.status.loadBalancer.ingress[*].hostname`, không chỉ nhìn cột ADDRESS.

## Kết quả đã xác minh và giới hạn

Hostname status được ghi đúng. Sau đó BlogApp từng Degraded vì postservice pull image chậm, được xử lý riêng; không đổ mọi health issue còn lại cho Ingress. Cuối cùng BlogApp Synced/Healthy.

## Bài học và cách phòng ngừa

Ingress có status hostname không có nghĩa nó tự tạo ALB hoặc thay DNS. Health metadata và kiểm tra HTTP thật đều cần thiết.

## Gợi ý trả lời phỏng vấn

> Có lần GitOps Synced nhưng ứng dụng cứ Progressing. Em kiểm từng resource, thấy Ingress chưa có status vì Traefik dùng NodePort. Em cấu hình endpoint publish trong chart rồi đối chiếu lại status thay vì bỏ qua health check.

## Bằng chứng / nơi đối chiếu

GitOps PR sửa Traefik, merge revision `26385fb6884db06e691eb303ac050a54f5556f06`; output Ingress/BlogApp trong lịch sử phiên làm việc.

[Quay lại danh mục](README.md)
