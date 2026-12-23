# Tài liệu vận hành GitOps dev

[Phát hành Blue-Green](release-dev.md) · [Xử lý theo triệu chứng](incident-triage.md) · [RBAC và NetworkPolicy](access-matrix.md)

| Việc cần làm | Đọc theo thứ tự |
|---|---|
| Đối chiếu bản phát hành | [Digest đã chọn](../environments/dev/release-values.yaml) → [Hai tình huống Abort](../README.md#kiểm-chứng-blue-green) → [Phân tích Green](bluegreen-analysis.md) |
| Merge xong chưa thấy thay đổi | [Webhook](github-webhook-dev.md) → [Chính sách sync](platform-auto-sync.md) → [Kiểm tra CMP](cmp-test-cases.md) |
| Kiểm tra Green, Promote hoặc Abort | [Analysis](bluegreen-analysis.md) → [Dashboard và revert](rollouts-dashboard-dev.md) |
| Mở dashboard nội bộ | [Cloudflare Tunnel và Access](cloudflare-tunnel-dev.md) |
| Theo dõi một request | [Monitoring](monitoring-dev.md) → [Dashboard](blogapp-dashboard.md) → [Slack](slack-alerts.md) → [Thử cảnh báo](metrics-alert-drill.md) |
| Đo tải và capacity | [k6](k6-dev-baseline.md) → [Gateway HPA](gateway-hpa-bluegreen.md) → [Cluster Autoscaler](cluster-autoscaler.md) → [Kubelet CSR](kubelet-serving-csr.md) |
| Xử lý sự cố | [53 hồ sơ](troubleshooting/README.md) · [Ôn vấn đáp](troubleshooting/PHONG-VAN.md) |

[Thiết kế Checkov và webhook ban đầu](ke-hoach-dev-checkov-argocd-webhook.md) giữ lại các phương án cũ. Khi chạy demo, lấy đường dẫn và chính sách từ các trang nghiệm thu ở trên.
