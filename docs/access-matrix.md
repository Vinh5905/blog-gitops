# Quyền vận hành và đường mạng dev

Đọc [manifest Rollouts](../platform/applications/dev/platform-rollouts-dev.yml) cùng [AppProject](../projects/rollouts-dev.yml). AppProject giới hạn tài nguyên Argo CD được sync. RBAC Kubernetes giới hạn thao tác của ServiceAccount sau khi triển khai.

| Đường truy cập | Kiểm soát | Giới hạn |
|---|---|---|
| Argo CD, Grafana | [Access và Tunnel](cloudflare-tunnel-dev.md), quyền bên trong ứng dụng | Kiểm riêng từng hostname, AUD và tài khoản |
| Rollouts Dashboard | Access, JWT tại connector, NetworkPolicy, RoleBinding | Dashboard dùng chung ServiceAccount. Đối chiếu giờ với Access log để điều tra |
| GitHub | [Webhook](github-webhook-dev.md) đúng `/api/webhook`, chữ ký HMAC | Chỉ yêu cầu refresh, quyền sync tùy Application |
| Prometheus, Alertmanager | Giữ nội bộ | Kiểm Service, Ingress và route thực tế khi thay chart |

## Role blogapp-rollouts-dashboard trong blogapp-dev

| Tài nguyên | Verb |
|---|---|
| rollouts, analysisruns, analysistemplates, experiments, deployments, replicasets | get, list, watch |
| pods | list, watch |
| rollouts/status | patch cho api-gateway-server, blog-client, commentservice, postservice, userauthservice |

Quyền patch status cho phép sửa thêm các trường trạng thái ngoài Promote và Abort. Role này không cấp patch spec cho Restart. Kiểm quyền hiệu lực vì các binding khác có thể cộng thêm quyền.

~~~bash
SA=system:serviceaccount:argo-rollouts:argo-rollouts-dashboard
kubectl auth can-i patch rollouts.argoproj.io/postservice --subresource=status -n blogapp-dev --as="$SA"
kubectl auth can-i patch rollouts.argoproj.io/postservice -n blogapp-dev --as="$SA"
kubectl auth can-i patch rollouts.argoproj.io/postservice --subresource=status -n default --as="$SA"
kubectl auth can-i get secrets -n blogapp-dev --as="$SA"
~~~

Sau khi xác nhận context dev, dùng tài khoản có quyền impersonate. Kỳ vọng lần lượt yes, no, no, no. Lỗi impersonate khiến bài kiểm chưa kết luận được.

## NetworkPolicy ingress TCP 3100

Policy `rollouts-dashboard-from-cloudflared` chọn Pod dashboard ở argo-rollouts. Trong cùng một peer, namespace phải là `cloudflare-tunnel` và Pod phải có `app.kubernetes.io/name=cloudflared`.

| Namespace đúng | Nhãn Pod đúng | Kỳ vọng với Pod thường |
|---|---|---|
| Có | Có | Kết nối được |
| Có | Không | Chặn |
| Không | Có | Chặn |
| Không | Không | Chặn |

Khi đo, kiểm endpoint Ready, CNI thực thi policy và các policy khác cùng chọn Pod. Ghi kết quả TCP tách khỏi HTTP 403. Chính sách chỉ giới hạn ingress của dashboard, không bao phủ egress hay mọi dashboard khác. Hạn chế quyền tạo Pod và đổi nhãn trong namespace connector.
