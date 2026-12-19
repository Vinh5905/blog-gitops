# Xử lý sự cố theo triệu chứng

Bắt đầu bằng `kubectl config current-context`. Xác nhận đúng dev và giờ UTC. Ghi hostname, đường dẫn đã bỏ query nhạy cảm, HTTP status, Ray ID hoặc Trace ID, revision Git và thời điểm cuối còn hoạt động. Nếu đang rollout, giữ nguyên active trong lúc xác định lỗi.

| Triệu chứng | Kiểm tra đầu tiên | Quyết định |
|---|---|---|
| Không mở được web | So DNS, chứng chỉ, mã HTTP, Cloudflare Events và target health ALB | Nếu có challenge, đối chiếu rule. Nếu origin lỗi, kiểm target và Traefik trước khi sửa ứng dụng |
| Dashboard 403 | Tra Access decision, hostname, AUD và thời gian | Blocked thì kiểm policy. Allowed thì kiểm [Tunnel](cloudflare-tunnel-dev.md), sau đó quyền ứng dụng |
| Rollouts không Promote | Xem phase, pause, AnalysisRun và hash | Healthy ổn định có thể không có Green. Khi thật sự bị Forbidden, kiểm [RBAC](access-matrix.md) |
| Git đã merge nhưng UI cũ | So head, revision, operation và image digest | Revision cũ thì tra [webhook](github-webhook-dev.md). Revision mới thì kiểm [manual sync](platform-auto-sync.md), Pod template và cache trình duyệt |
| Sync lỗi trước rollout | Đọc trạng thái Job, Events, lỗi Flyway đã lọc | Dừng release khi checksum hoặc schema lệch. Kiểm lại migration và backup trước khi sửa |
| Pod Pending | Xem FailedScheduling, request, affinity, PVC và AZ | Đối chiếu [ASG](cluster-autoscaler.md) khi thiếu tài nguyên. Volume sai AZ cần xử lý topology |
| Nhiều Pod restart cùng lúc | Nhóm theo node, giờ restart, lastState, OOMKilled, probe, Node Conditions | So CPU, RAM, I/O và sự kiện node trong cùng khoảng. Tránh kết luận từ một mẫu hiện tại |
| Grafana trống hoặc sidecar 401 | Phân biệt lỗi đăng nhập, quyền datasource, lỗi reload và SQLite | Xem [lockout](troubleshooting/42-grafana-admin-secret-database-lockout.md) và [monitoring](monitoring-dev.md) trước khi xoay secret |
| Alarm backup | Đối chiếu lần hoàn chỉnh gần nhất, timer, trạng thái dev và lịch bảo trì | Theo [runbook độc lập](https://github.com/Vinh5905/blog-infra/blob/main/docs/runbooks/08-backup-monitoring.md), giữ bộ tốt gần nhất |

~~~bash
kubectl -n argocd get applications.argoproj.io
kubectl -n blogapp-dev get rollout,rs,pods,jobs -o wide
kubectl -n blogapp-dev get events --sort-by=.metadata.creationTimestamp
kubectl get nodes
~~~

Chỉ đóng sự cố khi lặp lại đúng thao tác ban đầu thành công, xác nhận quyền bị từ chối vẫn đúng, active ổn định và cảnh báo liên quan đã phục hồi. Ghi nguyên nhân đã có bằng chứng, thay đổi, cách hoàn nguyên và điều còn chưa xác định vào [nhật ký sự cố](troubleshooting/README.md).
