# Kế hoạch dev bổ sung Checkov và webhook Argo CD

> [Kết quả ngày 19/12/2026](github-webhook-dev.md) thay thế phương án Ingress webhook trong kế hoạch gốc.

Ngày cập nhật 18/11/2026. Phạm vi phục vụ môi trường dev và demo cuối kỳ môn Công nghệ DevOps.

Bản kế hoạch gốc ngày 18/11. Đến 12/12 đã có [auto-sync nền tảng](platform-auto-sync.md), [Alloy, Loki, Tempo và metrics](monitoring-dev.md). Xem [tổng hợp nghiệm thu](../README.md). Để xác nhận webhook cần delivery và thời điểm refresh tương ứng. Trạng thái Synced riêng lẻ chưa đủ.

Thứ tự hướng dẫn toàn bộ phần còn lại được thống nhất tại [kế hoạch hoàn thiện dev trong blog-infra](../../blog-infra/docs/ke-hoach-hoan-thien-dev.md). Tài liệu hiện tại cung cấp thiết kế chi tiết cho các bổ sung, kết hợp với chương GitOps và checklist vận hành gốc.

## 1. Mục tiêu và vị trí trong lộ trình

- Checkov kiểm tra cấu hình hạ tầng và Kubernetes trong PR trước khi triển khai.
- Webhook giúp Argo CD phát hiện commit GitOps sớm, sau đó auto-sync triển khai trạng thái mong muốn.
- Khi demo, nhóm chứng minh được cấu hình vi phạm bị chặn và cấu hình hợp lệ được triển khai tự động sau khi merge.

| Chặng | Công việc | Đầu ra nghiệm thu |
| --- | --- | --- |
| 1 | Chuẩn bị ConfigMap/Secret thật và ba migration Job | Config Application Synced/Healthy, Flyway tạo bảng trên ba database RDS |
| 2 | Deploy BlogApp theo digest từ CI | Frontend, gateway và ba backend hoạt động qua URL dev |
| 3 | Bổ sung Checkov vào CI của infra và GitOps | PR vi phạm policy bị chặn, PR đã sửa qua kiểm tra |
| 4 | Kết nối webhook và bật auto-sync cho Application ứng dụng dev | Merge GitOps kích hoạt refresh và sync, revision triển khai khớp commit |
| 5 | Hoàn thiện Prometheus/Grafana, Loki và Tempo, dùng Alloy thu log và nhận trace | Có metrics, log và trace của request thật |
| 6 | Kiểm R2 preview/analysis/promote/abort/revert | Release lỗi giữ được bản đang phục vụ, revert hội tụ về digest tốt |
| 7 | Hoàn thiện HPA → Cluster Autoscaler → ASG và kiểm lifecycle | Tạo tải tăng pod/node, giảm tải drain được và Terraform không reset desired |
| 8 | Backup/restore và tổng hợp evidence | Phục hồi state/etcd/RDS/config/key theo runbook, lưu kết quả và rehearsal demo |

Có thể triển khai Checkov song song với hai chặng đầu. Bật auto-sync ứng dụng sau khi config và migration đã chạy ổn định. Nếu HPA cần thêm quyền tài nguyên, cập nhật AppProject cùng manifest tương ứng. Chặng kiểm lại nền và file/code trọng tâm của mỗi phần nằm trong lộ trình thống nhất.

## 2. Phân công theo repository

| Repository | Phần việc |
| --- | --- |
| `blog-infra` | Workflow Checkov cho Terraform, cấu hình endpoint webhook qua hạ tầng hiện có, cấu hình Argo CD do playbook `50-argocd.yml` quản lý |
| `blog-gitops` | Workflow Checkov cho manifest/Helm, khai báo auto-sync trong Application, chart/config/release digest và tài liệu nghiệm thu |
| `blog_app_microservices` | Tiếp tục kiểm thử, quét và publish image đã kiểm chứng, cung cấp digest cho GitOps |
| GitHub Settings của `blog-gitops` | Đăng ký webhook push gửi đến Argo CD và cấu hình shared secret |

Argo CD hiện được cài qua Ansible/Helm ở `blog-infra`. Cập nhật cấu hình release đó tại nơi đang sở hữu để tránh hai bộ cấu hình cùng quản lý Argo CD.

## 3. Triển khai Checkov

### 3.1 Phạm vi quét

Trong `blog-infra`, thêm GitHub Actions workflow chạy khi mở/cập nhật PR có thay đổi Terraform hoặc cấu hình scanner. Quét thư mục mã Terraform và các module nội bộ được môi trường dev sử dụng. Ghi rõ đường dẫn đã quét trong artifact.

Trong `blog-gitops`, thêm workflow chạy khi PR thay đổi chart, values, manifest hoặc cấu hình scanner. Render chart theo cấu hình dev rồi quét manifest Kubernetes. Kiểm tra cả các chế độ render đang dùng, gồm config và app khi chart có đủ tài nguyên tương ứng. Quét thêm các manifest được apply trực tiếp như Application, AppProject và platform manifests.

Renderer config sử dụng bộ giá trị giả phục vụ CI, có đủ các trường bắt buộc của chart. Lưu fixture và lệnh render trong repo để người khác chạy lại được. Secret thật và private age key tiếp tục được quản lý theo luồng SOPS hiện có.

Chọn policy phù hợp cho Terraform và Kubernetes, ví dụ giới hạn nguồn truy cập Security Group, bảo vệ database, pod chạy non-root và khai báo tài nguyên container. Trước khi đặt thành gate, chạy baseline và ghi rõ Check ID, resource bị báo, lý do và cách xử lý.

### 3.2 Các bước thực hiện

1. Pin phiên bản Checkov và action/container theo quy ước của repository.
2. Chạy baseline trên cấu hình dev hiện tại, rà từng finding và chọn tập policy cần enforce cho đồ án.
3. Sửa các finding áp dụng được. Với ngoại lệ được nhóm chấp nhận, ghi resource, Check ID, lý do, người phụ trách và điều kiện xem xét lại ngay cạnh cấu hình ngoại lệ.
4. Thêm job CI có mã thoát thất bại khi policy được chọn vi phạm hoặc scanner/render gặp lỗi. Lưu báo cáo JSON hoặc JUnit để truy vết.
5. Đặt tên check ổn định và thêm vào required checks của ruleset `main` sau khi workflow chạy được.
6. Kiểm tra PR có cấu hình vi phạm, sau đó sửa cùng PR và xác nhận check qua.

Tập policy enforce cần có danh sách rõ ràng trong cấu hình scanner. Nếu giai đoạn đầu dùng chế độ báo cáo để xử lý baseline, ghi trạng thái đó trong báo cáo tiến độ. Tiêu chí hoàn thành yêu cầu gate đã được enforce cho tập policy nhóm chọn.

### 3.3 Tiêu chí nghiệm thu

- Có check Checkov trên PR của `blog-infra` và `blog-gitops`.
- Báo cáo chỉ ra được resource và Check ID khi có vi phạm.
- PR cố ý vi phạm bị required check chặn merge.
- Sau khi sửa, cùng policy đó qua kiểm tra và PR đủ điều kiện merge.
- Các manifest chart được render thành công trước khi đưa vào scanner, artifact thể hiện phạm vi quét và phiên bản công cụ.

Checkov hỗ trợ Terraform, Kubernetes và Helm, đồng thời có tích hợp GitHub Actions. [Tài liệu Checkov](https://www.checkov.io/), [tích hợp GitHub Actions](https://www.checkov.io/4.Integrations/GitHub%20Actions.html).

## 4. Triển khai webhook và auto-sync Argo CD

### 4.1 Luồng mong muốn

1. Source CI kiểm thử và publish image lên GHCR.
2. Nhóm hoặc bot tạo PR cập nhật digest và cấu hình release trong `blog-gitops`.
3. Các required checks qua, PR GitOps được review và merge vào `main`.
4. GitHub gửi sự kiện push đến endpoint HTTPS `/api/webhook` của Argo CD.
5. Argo CD refresh Application theo repo/revision, so sánh manifest và tài nguyên đang chạy.
6. Application đã bật auto-sync thực hiện sync khi có thay đổi cần triển khai. Các PreSync migration Job hoàn tất trước rollout ứng dụng.
7. Kiểm tra revision, Sync/Health và chức năng BlogApp sau triển khai.

Webhook kích hoạt refresh. Chính sách `automated` của Application quyết định việc tự sync. Commit trong repo source cần tạo ra cập nhật digest trong repo GitOps để đi hết luồng triển khai.

### 4.2 Endpoint và xác thực webhook

Cấu hình local hiện tại của Argo CD là Service `ClusterIP` và ingress đang tắt trong `blog-infra/ansible/files/argocd-values.yml`. Cần bổ sung đường HTTPS mà GitHub truy cập được tới `/api/webhook` trước khi đăng ký webhook.

- Chọn hostname webhook dev trong domain nhóm quản lý và cấp certificate TLS tin cậy.
- Cấu hình route `/api/webhook` đến `argocd-server`, kiểm tra đường mạng và TLS từ phía GitHub.
- Tạo shared secret riêng cho webhook, cấu hình cùng giá trị trong GitHub và key `webhook.github.secret` của Secret `argocd-secret` qua cơ chế quản lý secret của nhóm.
- Trong Settings của repo `blog-gitops`, thêm webhook có payload URL `https://<hostname-webhook-dev>/api/webhook`, content type `application/json`, sự kiện push và bật kiểm tra SSL.
- Giữ polling hiện tại làm dự phòng khi webhook bị gián đoạn.

Hostname trong mẫu phải được thay bằng endpoint thật đã kiểm chứng. Khi routing qua reverse proxy, kiểm tra header chữ ký GitHub đến được Argo CD. UI quản trị tiếp tục sử dụng đường truy cập operator đã cấu hình.

### 4.3 Chính sách auto-sync dev

Thêm chính sách sau vào Application ứng dụng dev sau khi chart và các migration Job đã được kiểm chứng.

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
      prune: false
```

`selfHeal` cho phép Argo CD sửa sai lệch tài nguyên ứng dụng về cấu hình trong Git. Với HPA, cấu hình quyền sở hữu/ignore khác biệt của trường replicas để HPA và Argo CD phối hợp đúng.

Kế hoạch ban đầu đặt `prune: false` để nhóm review riêng việc xóa tài nguyên. Khi cần bật prune, kiểm tra các tài nguyên bị ảnh hưởng và xác nhận hành vi xóa trong dev trước khi cập nhật chính sách.

Application `blogapp-dev-config` cần Synced/Healthy với đúng config revision trước full sync ứng dụng có PreSync Job. Khi một release đổi cả Secret/ConfigMap và app, thực hiện bước sync và kiểm tra config trước, rồi mới đưa cập nhật app vào luồng auto-sync. Việc restart workload dùng biến môi trường từ Secret cần được thể hiện trong release/pod template.

Rà riêng chính sách của `platform-root-dev` và từng Application con. Auto-sync của root quản lý các Application manifest dưới `platform/applications/dev`; chính sách của Application ứng dụng được khai báo tại Application đó.

### 4.4 Tiêu chí nghiệm thu

- GitHub Recent deliveries ghi nhận sự kiện push gửi thành công tới endpoint webhook và nhận HTTP thành công.
- Sau merge GitOps, Argo CD refresh Application và triển khai đúng commit mà người demo không cần bấm Refresh/Sync.
- Ghi thời điểm push, webhook delivery và lúc sync bắt đầu để chứng minh phản hồi theo sự kiện.
- Full sync chạy migration trước rollout, cuối cùng Application Synced/Healthy và request BlogApp thành công.
- Khi một webhook bị gián đoạn trong bài kiểm chứng, polling vẫn phát hiện commit và hệ thống hội tụ về Git.
- Thử thay đổi một trường của workload do GitOps quản lý, ví dụ label trên pod template, rồi xác nhận self-heal phục hồi cấu hình từ Git.

[Tài liệu webhook Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/), [chính sách automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 5. Dùng Alloy chung cho log và trace

Quyết định bổ sung ngày 18/11/2026 theo hướng gộp chức năng collector cho môi trường dev. Triển khai một Helm release Grafana Alloy, cấu hình hai pipeline để thu log Kubernetes về Loki và nhận trace OTLP từ ứng dụng rồi gửi về Tempo. Alloy đảm nhận vai trò collector đã được giao cho OpenTelemetry Collector riêng trong thiết kế trước.

| Dữ liệu | Luồng triển khai dev |
| --- | --- |
| Metrics | Actuator/Micrometer và các exporter → Prometheus → Grafana |
| Logs | Log JSON stdout của container → Alloy → Loki → Grafana |
| Traces | OpenTelemetry Java Agent trong gateway/backend → Alloy qua OTLP → Tempo → Grafana |
| Alerts | Rule trong Prometheus → Alertmanager → kênh thông báo của nhóm |

OpenTelemetry Java Agent cung cấp instrumentation trong tiến trình Java để tạo span HTTP/JDBC và truyền trace context giữa các service. Alloy tiếp nhận, xử lý và chuyển tiếp các span đó. Các ứng dụng cần cấu hình tên service, nhãn môi trường/release và endpoint OTLP trỏ tới Service Alloy.

### 5.1 Các bước thực hiện

1. Đưa Helm release Alloy được pin phiên bản và cấu hình vào `blog-gitops`. Bắt đầu bằng DaemonSet cho log theo node, lọc target thuộc node tương ứng để mỗi log có một collector phụ trách.
2. Tạo Service nội bộ cho OTLP và cấu hình `otelcol.receiver.otlp` của Alloy lắng nghe trên địa chỉ pod. Chọn OTLP gRPC cổng 4317 hoặc OTLP HTTP cổng 4318, đồng bộ giao thức đó với Java agent.
3. Thêm processor giới hạn bộ nhớ và batch, cùng exporter OTLP gửi trace sang Tempo. Cấu hình tài nguyên và quyền truy cập Kubernetes phù hợp với cách thu log đã chọn.
4. Cài Java agent đã pin vào gateway và ba backend, cấu hình propagation để request qua các service tạo được trace liên tục. Đưa trace ID vào log ứng dụng để liên kết truy vấn trong Grafana.
5. Cấu hình NetworkPolicy cho ứng dụng gửi OTLP tới Alloy, Alloy gửi log tới Loki và trace tới Tempo. Khi Service Alloy phân phối request qua các pod DaemonSet, bộ đếm/tổng hợp trace theo toàn trace cần được thiết kế thêm nếu đưa tail sampling vào phạm vi sau này.
6. Cấu hình các data source Prometheus, Loki và Tempo trong Grafana, thiết lập liên kết từ log có trace ID sang trace tương ứng.

### 5.2 Tiêu chí nghiệm thu

- Log của gateway và ba backend xuất hiện trên Loki, có service và environment, kiểm tra không thu trùng do nhiều Alloy pod cùng đọc một target.
- Tạo bài qua URL dev sinh trace có các span gateway → postservice → JDBC trong Tempo.
- Từ log request trong Grafana mở được trace tương ứng, đối chiếu service và release đang deploy.
- Prometheus scrape được metrics ứng dụng và metrics sức khỏe Alloy. Dashboard thể hiện được lỗi gửi dữ liệu hoặc dữ liệu bị loại khi có sự cố collector.
- Ghi lại số Alloy pod, requests/limits và mức sử dụng thực tế để giải thích chi phí tài nguyên trong báo cáo.

Alloy có các thành phần nhận OTLP và chuyển trace tới Tempo, đồng thời hỗ trợ thu log Kubernetes gửi Loki. [Alloy và Tempo](https://grafana.com/docs/tempo/latest/set-up-for-tracing/instrument-send/set-up-collector/grafana-alloy/), [thu log Kubernetes bằng Alloy](https://grafana.com/docs/alloy/latest/collect/logs-in-kubernetes/).

## 6. Kịch bản demo cuối kỳ và bằng chứng

| Kịch bản | Thao tác chính | Bằng chứng cần lưu |
| --- | --- | --- |
| Policy chặn thay đổi | Mở PR có cấu hình vi phạm một Check ID đã chọn, sau đó sửa | Link PR, log Checkov trước/sau và required check |
| Triển khai theo sự kiện | Merge PR GitOps thay digest ứng dụng | Commit, GitHub webhook delivery, revision và lịch sử sync Argo CD |
| Migration trước app | Full sync release cần migration | Log ba Job, lịch sử Flyway và trạng thái rollout |
| Theo dõi release | Gửi request tạo bài qua URL dev | Dashboard request/error/latency, log cùng trace ID và trace qua backend/database |
| HPA | Tạo tải sau khi cấu hình requests và HPA | CPU/memory, số replica trước/trong/sau tải và trạng thái pod |
| Cluster Autoscaler/lifecycle | Tạo tải đủ khiến pod Pending do thiếu capacity, sau đó giảm tải | ASG desired/node tăng, tự join và scale-in có drain/PDB/NTH |
| Khôi phục release | Revert commit GitOps để dùng digest ổn định đã kiểm chứng | Commit revert, trạng thái sync và smoke test với schema tương thích |
| Backup/restore | Phục hồi DB kiểm thử và các thành phần state/etcd/config/key theo runbook | Báo cáo restore, data/history và số đo RPO/RTO |

Lưu links và các báo cáo đã kiểm tra dữ liệu nhạy cảm trong hồ sơ nghiệm thu. Chỉ đánh dấu hoàn thành sau khi thực hiện từng kịch bản trên môi trường dev.
