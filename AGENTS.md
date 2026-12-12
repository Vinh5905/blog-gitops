# AGENTS.md — blog-gitops

Hướng dẫn cho teammate và coding agent làm việc từ thư mục gốc repo. Repo này quản lý trạng thái mong muốn của ứng dụng và platform dev. [blog_app_microservices](https://github.com/Vinh5905/blog_app_microservices) build và phát hành image. [blog-infra](https://github.com/Vinh5905/blog-infra) sở hữu AWS, kubeadm, bootstrap Argo CD và CMP.

## Đọc trước khi sửa

1. [README](README.md), [kế hoạch chính thức](https://github.com/Vinh5905/blog-infra/blob/main/docs/ke-hoach-hoan-thien-dev.md) và [policy đồng bộ](docs/platform-auto-sync.md).
2. Chạy `git status --short --branch`, `git diff --stat` và `git diff --cached --stat`. Giữ nguyên thay đổi chưa bàn giao. Với checkout sạch, fetch origin và tạo nhánh theo mục đích từ origin/main, ví dụ `feat/...`, `fix/...`, `docs/...` hoặc `test/...`.
3. Xác nhận context dev trước khi xem cluster. Không ghi kubeconfig, token, private key, Secret đã giải mã hoặc manifest chứa chúng vào Git, CI log hay ảnh demo.

## Mốc bàn giao 12/12/2026

GitOps #51 `bbad434`, source #21 `e947c8b`, infra #16 `a4fdff3`. Sau scale-in, năm Rollout đủ replica, hai worker Ready, smoke HTTPS đạt. Đây là mốc đã quan sát. Kiểm tra lại trước khi suy luận về trạng thái đang chạy.

- [Analysis](docs/bluegreen-analysis.md) đã thử Green trên bốn service Java. Ca lỗi PostService xác nhận abort trước cutover và revert qua Git.
- [HPA Gateway](docs/gateway-hpa-bluegreen.md) và [Cluster Autoscaler](docs/cluster-autoscaler.md) đã thử riêng. Chưa có bằng chứng HPA gây Pending rồi tăng worker trong cùng bài.
- [Observability](docs/monitoring-dev.md) có Prometheus, Grafana, Alloy, Loki, Tempo và [Slack](docs/metrics-alert-drill.md). Tra [troubleshooting](docs/troubleshooting/README.md) trước khi lặp lại thao tác recovery.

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

## Việc tiếp theo

Phối hợp infra thử DR cô lập trước. Sau đó kiểm webhook, polling, self-heal và prune, triển khai Access/Tunnel cho Argo CD, Grafana, Rollouts rồi kiểm Cloudflare Security và demo liên hoàn. Các route dashboard mới vẫn là kế hoạch. Giữ Prometheus và Alertmanager nội bộ. Ghi SHA, thời gian, kết quả thật, giới hạn và cách hoàn nguyên vào hồ sơ đúng chủ đề trong docs. Phân biệt merge, sync, promote và nghiệm thu.
