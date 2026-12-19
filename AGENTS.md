# AGENTS.md — blog-gitops

**Mốc đối chiếu 19/12/2026** · Source `1d2a953`, GitOps `ee24e97`, infra `de1460f`. Kiểm lại HEAD, môi trường và quyền trước thao tác. Giữ nguyên thay đổi chưa bàn giao. Dùng nhánh theo mục đích như `docs/...`, `feat/...`, `fix/...` hoặc `test/...`. Không đưa bí mật vào log, tài liệu hay ảnh demo.

[Phát hành Blue-Green](docs/release-dev.md) · [Xử lý theo triệu chứng](docs/incident-triage.md) · [RBAC và NetworkPolicy](docs/access-matrix.md)

Hướng dẫn cho teammate và coding agent làm việc từ thư mục gốc repo. Repo này quản lý trạng thái mong muốn của ứng dụng và platform dev. [blog_app_microservices](https://github.com/Vinh5905/blog_app_microservices) build và phát hành image. [blog-infra](https://github.com/Vinh5905/blog-infra) sở hữu AWS, kubeadm, bootstrap Argo CD và CMP.

## Đọc trước khi sửa

1. [README](README.md), [kế hoạch chính thức](https://github.com/Vinh5905/blog-infra/blob/main/docs/ke-hoach-hoan-thien-dev.md) và [policy đồng bộ](docs/platform-auto-sync.md).
2. Chạy `git status --short --branch`, `git diff --stat` và `git diff --cached --stat`. Giữ nguyên thay đổi chưa bàn giao. Với checkout sạch, fetch origin và tạo nhánh theo mục đích từ origin/main, ví dụ `feat/...`, `fix/...`, `docs/...` hoặc `test/...`.
3. Xác nhận context dev trước khi xem cluster. Không ghi kubeconfig, token, private key, Secret đã giải mã hoặc manifest chứa chúng vào Git, CI log hay ảnh demo.

## Mốc vận hành dev

Ngày 19/12 ghi nhận 16 Application Healthy/Synced và năm Rollout Healthy. Xem [11 app tự sync và 5 app manual](docs/platform-auto-sync.md). [Webhook](docs/github-webhook-dev.md) qua Tunnel đã có bằng chứng refresh sau PR #83. Kiểm operation và revision riêng. Dashboard Argo CD, Grafana và Rollouts dùng [Access](docs/cloudflare-tunnel-dev.md). Giữ Prometheus và Alertmanager nội bộ.

Tra [troubleshooting](docs/troubleshooting/README.md) trước khi lặp thao tác. HPA và Autoscaler từng được kiểm riêng. Chỉ kết luận liên hoàn khi có sự kiện cùng lần thử.

## Chọn đúng nơi sửa

| Phạm vi | File và ràng buộc |
|---|---|
| Phiên bản phát hành | [release-values.yaml](environments/dev/release-values.yaml) do CI nguồn tạo PR. Kiểm SHA, năm image app và ba image Flyway theo digest. Không thay bằng tag trôi nổi. |
| Cấu hình | [Chart](charts/blogapp) và [values dev](environments/dev/values.yaml). Hai chế độ config và app dùng overlay khác nhau. File secrets.enc.yaml chỉ lưu dưới dạng SOPS. Dùng fixture ci/config-values.yaml cho CI. |
| Bootstrap | [AppProject](projects), [platform root](bootstrap/dev/root-application.yml), [app](environments/dev/app-application.yaml) và [config](environments/dev/config-application.yaml). Đối chiếu resource live. Merge thay đổi project hoặc Application bootstrap có thể cần apply riêng đúng SHA. |
| Platform | [Application con](platform/applications/dev). Kiểm allowlist repo, loại resource, namespace, version chart và tài nguyên có PVC trước khi đổi policy. |
| Dashboard | [JSON và Kustomize](platform/manifests/dev/monitoring). Export từ Grafana, giữ UID và datasource phù hợp, kiểm ConfigMap render. Thay đổi trên UI chưa cập nhật Git. |

## Kiểm tra trước PR

Chạy trong Bash từ repo root, ưu tiên Linux/WSL với Helm, kubectl, Python 3 có PyYAML và Docker đang chạy. Dùng checkout thử riêng khi cần. Khối sau dùng dữ liệu giả, không apply lên cluster. Docker có thể cần tải image promtool.

~~~bash
(
  set -eu
  out=$(mktemp -d)
  echo "Thư mục kết quả tạm: $out"
  for mode in config app; do
    overlay=ci/config-values.yaml
    if [ "$mode" = app ]; then overlay=environments/dev/release-values.yaml; fi
    helm lint charts/blogapp --namespace blogapp-dev -f environments/dev/values.yaml -f "$overlay" --set "chartMode=$mode"
    helm template blogapp charts/blogapp --namespace blogapp-dev -f environments/dev/values.yaml -f "$overlay" --set "chartMode=$mode" > "$out/$mode.yaml"
  done
  dir=platform/manifests/dev/monitoring
  kubectl kustomize "$dir" > "$out/monitoring.yaml"
  python ci/test-hpa.py
  python ci/rollout-pods.py "$out/app.yaml" "$out/rollout-pods.yaml"
  python ci/test-alert-rules.py "$out/monitoring.yaml"
  for dash in blogapp-overview blogapp-gateway-hpa; do
    python ci/validate-dashboard.py "$dir/$dash.json" "$out/monitoring.yaml"
  done
  git diff --check
)
~~~

Đối chiếu [workflow](.github/workflows/gitops.yml) cho Checkov và phiên bản công cụ. Với chart platform bên ngoài, render thêm chart đúng targetRevision và valuesObject của Application thay đổi. Lint BlogApp không kiểm các chart này.

## Sau merge và khi gặp sự cố

~~~bash
kubectl config current-context
kubectl -n argocd get applications.argoproj.io
kubectl -n blogapp-dev get rollouts.argoproj.io,hpa,jobs
kubectl -n blogapp-dev get analysisruns.argoproj.io --sort-by=.metadata.creationTimestamp
kubectl -n blogapp-dev get pods -o wide
~~~

- So khớp revision và operation mới nhất. Với chart ngoài repo, kiểm cả SHA của root và version chart con. Ở mốc #51, config, monitoring stack, Alloy, Loki và Tempo chưa khai báo automated. Kiểm tra từng Application trước khi kết luận sync bị lỗi.
- Kiểm tra Job PreSync, selector và endpoint Green, AnalysisRun đúng hash, rồi smoke preview. Không dùng HTTPS active để chứng minh Green. Giữ promote thủ công theo phạm vi được giao. Nếu Green lỗi, giữ active, lấy log và xác định thay đổi cần revert qua PR. Kiểm tương thích schema trước rollback.
- Không ghi đè selector của Rollouts hoặc replicas Gateway do HPA quản lý. Sau promote, kiểm Blue về 0 sau thời gian chờ, HTTPS và Argo CD. Không bật prune hàng loạt để dọn drift.

## Nghiệm thu và cập nhật tài liệu

Theo [phiếu bước 11](https://github.com/Vinh5905/blog-infra/blob/main/docs/final-acceptance-dev.md). Ghi SHA, giờ, kết quả, giới hạn và cách hoàn nguyên. Khi đổi policy, kiểm cả ca được phép và bị từ chối rồi cập nhật ma trận quyền. Khi đổi sync policy, đối chiếu Git và live trước khi sửa số lượng trong tài liệu.
