# BlogApp GitOps

[Ứng dụng dev](https://blogapp-dev.todicode.tech) · [Argo CD](https://argocd-dev.todicode.tech) · [Grafana](https://grafana-dev.todicode.tech) · [Rollouts](https://rollouts-dev.todicode.tech/rollouts/)

**Lần kiểm tra webhook ngày 19/12/2026** · [PR #83](https://github.com/Vinh5905/blog-gitops/pull/83) tại `ee24e97`. Argo CD nhận [webhook](docs/github-webhook-dev.md) từ main và refresh sau khoảng 3 giây. Cả 16 Application Synced và Healthy, năm Rollout giữ nguyên hash. Đây là số liệu tại thời điểm kiểm tra.

[Danh mục tài liệu](docs/README.md) · [Bước 11 và tiêu chí nghiệm thu](https://github.com/Vinh5905/blog-infra/blob/main/docs/final-acceptance-dev.md)

## Kiến trúc tổng quan

![Luồng CI/CD và GitOps của BlogApp trên AWS, triển khai Blue-Green, giám sát và sao lưu](docs/images/blogapp-dev-architecture.png)

[Xem ảnh gốc (4800 × 3100)](docs/images/blogapp-dev-architecture.png) · [Khám phá sơ đồ tương tác](https://vinh5905.github.io/blogapp-architecture/#overview)

## Từ mã nguồn đến cụm dev

1. [Source CI](https://github.com/Vinh5905/blog_app_microservices/actions/runs/50770990759) tại `196b42e` phát hành năm image ứng dụng và ba image Flyway. [PR #85](https://github.com/Vinh5905/blog-gitops/pull/85) ghim tám digest trong [release-values.yaml](environments/dev/release-values.yaml).
2. [Hạ tầng](https://github.com/Vinh5905/blog-infra/blob/main/docs/tien-do-dev.md) cấp cluster kubeadm trên EC2, RDS, OIDC và hai nhóm worker. Ansible bootstrap Argo CD. Kiểm tra AppProject và quyền trước khi thêm chart hoặc loại resource mới.
3. [Chart](charts/blogapp) dùng [values dev](environments/dev/values.yaml). Config và app có vòng đời riêng. Flyway chạy qua Job PreSync. Kiểm tra Green, AnalysisRun và smoke trước khi promote. Khi thử abort, giữ active và khôi phục cấu hình mong muốn bằng Git.
4. [Platform](platform/applications/dev) quản lý các controller và observability. HPA quản lý replica Gateway, Rollouts chuyển selector, Cluster Autoscaler điều chỉnh số worker trong giới hạn Terraform.

## Kiểm chứng Blue-Green

Bốn dịch vụ Java dùng [AnalysisTemplate](charts/blogapp/templates/analysis-template.yaml) để kiểm tra khả năng thu thập metrics của Green theo hash. Cần ba lần đạt, cách nhau 30 giây. Frontend bỏ qua bước này. Với cả năm Rollout, kiểm tra nghiệp vụ qua preview trước khi duyệt Promote.

| Diễn tập PostService | Kích hoạt | Khôi phục qua Git |
|---|---|---|
| Automatic Abort | [Ẩn endpoint metrics của Green](https://github.com/Vinh5905/blog-gitops/pull/88) | [PR #89](https://github.com/Vinh5905/blog-gitops/pull/89) |
| Manual Abort | [Tạo Green bằng restartTrigger](https://github.com/Vinh5905/blog-gitops/pull/90) | [PR #91](https://github.com/Vinh5905/blog-gitops/pull/91) |

Cây mã sau PR #91 trùng với PR #85. Khi kiểm tra cụm, đối chiếu selector của Service active với hash ổn định và chạy smoke test HTTPS.

## Tìm bằng chứng theo câu hỏi

| Câu hỏi | Kết quả và tài liệu |
|---|---|
| Green lỗi có nhận traffic? | [Analysis](docs/bluegreen-analysis.md) đạt trên bốn Java service. PostService đã thử abort và revert. Gate kiểm khả năng scrape theo revision, vẫn cần smoke nghiệp vụ. |
| Gateway có scale trong release? | [HPA và Blue-Green](docs/gateway-hpa-bluegreen.md) · 10 VU, 15 phút, 24.257 request, 0 HTTP failure. [Baseline k6](docs/k6-dev-baseline.md) là bài khác. |
| Worker có tự giảm? | [Cluster Autoscaler](docs/cluster-autoscaler.md) · 2 → 3 → 2 worker, một worker mỗi AZ sau thu hồi. Chưa chứng minh HPA tự gây Pending trong cùng bài. |
| Tìm request chậm ở đâu? | [Monitoring](docs/monitoring-dev.md) · [Overview](docs/blogapp-dashboard.md), Loki, Tempo và [dashboard HPA](platform/manifests/dev/monitoring/blogapp-gateway-hpa.json). |
| Cảnh báo đến được Slack? | [Cấu hình Slack](docs/slack-alerts.md) và [thử mất scrape PostService](docs/metrics-alert-drill.md) ghi nhận FIRING rồi RESOLVED. |
| Tìm nguyên nhân sự cố? | [53 hồ sơ](docs/troubleshooting/README.md) và [gợi ý vấn đáp](docs/troubleshooting/PHONG-VAN.md). |

## Kiểm tra chỉ đọc trên đúng context dev

~~~sh
kubectl config current-context
# Chỉ tiếp tục sau khi xác nhận đúng cluster dev.
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n argocd get applications.argoproj.io
kubectl -n blogapp-dev get rollouts.argoproj.io,hpa,jobs
kubectl -n blogapp-dev get analysisruns.argoproj.io --sort-by=.metadata.creationTimestamp
kubectl -n monitoring get ds,pods
kubectl -n kube-system get deployment cluster-autoscaler
~~~

Đối chiếu hash và thời điểm trước khi kết luận. AnalysisRun Failed cũ của bài thử âm có thể vẫn tồn tại dù active hiện khỏe.

## Kiểm tra khi phát hành lại

Chạy lại [k6 qua Cloudflare](docs/k6-dev-baseline.md), đo HPA và Cluster Autoscaler trong cùng cửa sổ. Phân biệt thiếu tài nguyên khi xếp lịch với CPU sử dụng cao. Khi đổi image, kiểm Green qua preview trước khi Promote. Xem [quyền trên Rollouts Dashboard](docs/rollouts-dashboard-dev.md) và [đường quản trị](docs/cloudflare-tunnel-dev.md).
