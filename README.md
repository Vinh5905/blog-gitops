# BlogApp GitOps

**Dev · 12/12/2026 · PR #51 · `bbad434`**. Sau khi tự thu hồi worker thứ ba, cả năm Rollout đủ replica, Argo CD báo Synced/Healthy và smoke HTTPS đạt. Đây là kết quả tại lần nghiệm thu, cần kiểm lại trước khi vận hành.

**19/12/2026** · [Nghiệm thu GitHub Webhook qua Cloudflare Tunnel](docs/github-webhook-dev.md). Push thử đã kích hoạt Argo CD refresh đúng SHA.

## Từ mã nguồn đến cụm dev

1. [Source CI](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48857934698) của `e947c8b` phát hành năm image ứng dụng và ba image migration. [release-values.yaml](environments/dev/release-values.yaml) lưu digest. Commit GitOps có thể đổi cấu hình mà giữ nguyên image.
2. [Hạ tầng](https://github.com/Vinh5905/blog-infra/blob/main/docs/tien-do-dev.md) cấp cluster kubeadm trên EC2, RDS, OIDC và hai nhóm worker. Ansible bootstrap Argo CD. Kiểm tra AppProject và quyền trước khi thêm chart hoặc loại resource mới.
3. [Chart](charts/blogapp) dùng [values dev](environments/dev/values.yaml). Config và app có vòng đời riêng. Flyway chạy qua Job PreSync. Kiểm tra Green, AnalysisRun và smoke trước khi promote. Khi thử abort, giữ active và khôi phục cấu hình mong muốn bằng Git.
4. [Platform](platform/applications/dev) quản lý các controller và observability. HPA quản lý replica Gateway, Rollouts chuyển selector, Cluster Autoscaler điều chỉnh số worker trong giới hạn Terraform.

## Tìm bằng chứng theo câu hỏi

| Câu hỏi | Kết quả và tài liệu |
|---|---|
| Green lỗi có nhận traffic? | [Analysis](docs/bluegreen-analysis.md) đạt trên bốn Java service. PostService đã thử abort và revert. Gate kiểm khả năng scrape theo revision, vẫn cần smoke nghiệp vụ. |
| Gateway có scale trong release? | [HPA và Blue-Green](docs/gateway-hpa-bluegreen.md) · 10 VU, 15 phút, 24.257 request, 0 HTTP failure. [Baseline k6](docs/k6-dev-baseline.md) là bài khác. |
| Worker có tự giảm? | [Cluster Autoscaler](docs/cluster-autoscaler.md) · 2 → 3 → 2 worker, một worker mỗi AZ sau thu hồi. Chưa chứng minh HPA tự gây Pending trong cùng bài. |
| Tìm request chậm ở đâu? | [Monitoring](docs/monitoring-dev.md) · [Overview](docs/blogapp-dashboard.md), Loki, Tempo và [dashboard HPA](platform/manifests/dev/monitoring/blogapp-gateway-hpa.json). |
| Cảnh báo đến được Slack? | [Cấu hình Slack](docs/slack-alerts.md) và [thử mất scrape PostService](docs/metrics-alert-drill.md) ghi nhận FIRING rồi RESOLVED. |
| Tìm nguyên nhân sự cố? | [47 hồ sơ](docs/troubleshooting/README.md) và [gợi ý vấn đáp](docs/troubleshooting/PHONG-VAN.md). |

## Kiểm tra chỉ đọc trên đúng context dev

~~~sh
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n argocd get applications.argoproj.io
kubectl -n blogapp-dev get rollouts.argoproj.io,hpa,jobs
kubectl -n blogapp-dev get analysisruns.argoproj.io --sort-by=.metadata.creationTimestamp
kubectl -n monitoring get ds,pods
kubectl -n kube-system get deployment cluster-autoscaler
~~~

Đối chiếu hash và thời điểm trước khi kết luận. AnalysisRun Failed cũ của bài thử âm có thể vẫn tồn tại dù active hiện khỏe.

## Việc tiếp theo

Ưu tiên [phục hồi dữ liệu dev](https://github.com/Vinh5905/blog-infra/blob/main/docs/04-nghiem-thu-va-van-hanh.md). Xác minh RDS, etcd, state và các khóa cần để giải mã, phục hồi trong môi trường tách biệt rồi ghi RPO/RTO. Chưa xác nhận HA, readiness cho production hoặc giới hạn tải tối đa.

Sau DR, thực hiện [nghiệm thu auto-sync](docs/platform-auto-sync.md), triển khai đường quản trị Argo CD, Grafana và Rollouts qua Access/Tunnel, kiểm tra Cloudflare Security trên hostname ứng dụng rồi diễn tập demo. Xem [kế hoạch và điều kiện chốt dev](https://github.com/Vinh5905/blog-infra/blob/main/docs/ke-hoach-hoan-thien-dev.md). Các hostname dashboard mới chưa được nghiệm thu.
