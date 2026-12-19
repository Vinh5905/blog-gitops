# Auto-sync cho nền tảng dev

## Đối chiếu Git và cluster ngày 19/12/2026

Có 11 Application tự đồng bộ với selfHeal bật và prune tắt. Năm Application thủ công là `blogapp-dev-config`, `platform-cloudflared-dev`, `platform-monitoring-dev`, `platform-loki-dev` và `platform-tempo-dev`. Khi cấu hình backend đổi, xem diff và sync config trước khi thay Pod template. Khi nâng chart, kiểm tra version, CRD và PVC. Khi sửa Tunnel, kiểm tra token và policy Access riêng.

[PR #83](github-webhook-dev.md) đã kiểm đường refresh trên main. Với chart ngoài, đối chiếu version của chart con và SHA Git của root riêng. Các bảng theo ngày bên dưới phản ánh từng giai đoạn.

## 2.2 · Chính sách cho năm Application thủ công ngày 12/12/2026

Lúc 13:49:54 UTC, cả 15 Application Synced/Healthy. Đối chiếu với Git 317c20b cho thấy 10 Application tự đồng bộ và 5 Application thủ công. Thay đổi trong nhánh này chỉ bật automated.enabled và selfHeal cho platform-alloy-dev, giữ prune=false và ServerSideApply=true. Sau khi root nhận bản merge, kỳ vọng 11 tự động và 4 thủ công. Chưa xác nhận trạng thái sau merge.

| Application | Chính sách đích | Điều cần kiểm soát |
|---|---|---|
| [platform-alloy-dev](../platform/applications/dev/platform-alloy-dev.yml) | Tự động, tự sửa drift | Cấu hình thu thập log, trace và endpoint |
| [blogapp-dev-config](../environments/dev/config-application.yaml) | Thủ công | Thứ tự Secret, cấu hình, Flyway và rollout |
| [platform-monitoring-dev](../platform/applications/dev/platform-monitoring-dev.yml) | Thủ công | CRD, webhook, Prometheus Operator, PVC và cảnh báo |
| [platform-loki-dev](../platform/applications/dev/platform-loki-dev.yml) | Thủ công | Schema, compactor, dữ liệu log và retention |
| [platform-tempo-dev](../platform/applications/dev/platform-tempo-dev.yml) | Thủ công | Trace, WAL, lưu trữ và nâng cấp chart |

### Alloy

DaemonSet dùng emptyDir 256Mi và configReloader, không có PVC dài hạn. Git revert có thể khôi phục cấu hình thu thập thường xuyên thay đổi. Self-heal sửa lệch cấu hình do thao tác ngoài Git. Pod bị thay thế có thể mất trạng thái tạm. Cấu hình sai có thể làm mất log, trace hoặc chuyển dữ liệu sai đích trên nhiều node.

Trước merge, review namespace, bộ lọc, RBAC và đích Loki/Tempo. Chạy python ci/test-alloy.py với Helm, PyYAML, curl và Docker. CI kiểm SHA-256 chart 1.16.0, render valuesObject và chạy Alloy v1.22.0 validate trên ConfigMap trong container không có mạng. Khi đổi chart phải kiểm lại digest và image. Validate không kiểm tra kết nối thật hoặc dữ liệu đến đích. Chart ghim phiên bản nên auto-sync không tự chọn phiên bản mới nhất.

### BlogApp Config

5 ConfigMap và 7 Secret do CMP quản lý độc lập với blogapp-dev. [Flyway PreSync](../charts/blogapp/templates/migration-jobs.yaml) đọc URL và thông tin đăng nhập từ ConfigMap và Secret. Nếu merge thay đổi phụ thuộc cùng lúc, migration có thể chạy trước khi Secret mới sẵn sàng. Pod dùng envFrom chỉ nạp biến khi khởi động.

Giữ đồng bộ thủ công để kiểm tra tính tương thích với phiên bản đang chạy, sync config và xác minh trước khi merge release phụ thuộc. Theo dõi migration, tạo lại Pod có kiểm soát khi cần và giữ promote Green thủ công. Chỉ xem xét tự động khi đã kiểm chứng thứ tự giữa hai Application và cách nạp lại cấu hình. Manual không tự đảm bảo thứ tự.

### Prometheus, Grafana và Alertmanager

kube-prometheus-stack 94.2.2 gồm Operator, CRD, admission webhook, Prometheus, Grafana, Alertmanager và exporter. PVC Prometheus 10 GiB, Grafana và Alertmanager mỗi bên 2 GiB. Đã từng [khởi động Operator khi CRD chưa sẵn sàng](monitoring-dev.md). Nâng cấp có thể ảnh hưởng việc nhận tài nguyên, thu metrics và gửi cảnh báo. Trước khi sync cần review diff CRD, webhook, PVC, kiểm tra Secret và thứ tự nâng cấp. Xác minh targets và cảnh báo sau sync. Dashboard và alert rules vẫn tự đồng bộ qua platform-monitoring-config-dev.

### Loki

Chart 21.6.5 dùng một replica, replication factor 1, TSDB schema v13 trên filesystem, PVC gp3 10 GiB và retention 72 giờ. Kiểm tra schema, storage class, PVC và compactor trước khi sync. Rút retention có thể xóa log và Git revert không lấy lại dữ liệu đã xóa. Kiểm tra truy vấn log cũ và log mới sau triển khai.

### Tempo

Chart 3.2.1 dùng một replica, PVC gp3 10 GiB và retention 72 giờ. Trace nằm ở /var/tempo/traces, WAL ở /var/tempo/wal. Thay backend, đường dẫn hoặc volume có thể gây gián đoạn và mất khả năng truy vấn. Trước khi sync cần kiểm tra tương thích WAL, gắn lại PVC và phương án khôi phục. Sau sync kiểm tra trace cũ và trace mới. Chưa nghiệm thu phục hồi dữ liệu telemetry cho cả Tempo và Loki.

### Kiểm chứng và hoàn nguyên

Giữ auto-prune tắt cho cả năm. Việc bỏ manifest cần review tài nguyên dư và quyết định xóa riêng. Tắt prune không chặn việc ứng dụng tự xóa dữ liệu theo retention. Không sửa policy promote Green, selector Rollouts hoặc replica HPA.

Sau merge, kiểm tra SHA main trên platform-root-dev, sau đó policy, chart revision 1.16.0 và trạng thái platform-alloy-dev bằng lệnh bên dưới. Nếu workload không có diff thì có thể không có operation mới. Kiểm tra số Pod Ready của DaemonSet monitoring-alloy trong monitoring, log mới trên Loki và trace mới trên Tempo. Nếu cần quay lại manual, revert riêng block automated qua PR, giữ syncOptions và kiểm tra root đã nhận commit. Nếu lỗi do cấu hình thu thập, revert cả thay đổi cấu hình gây lỗi và sync bản tốt có kiểm soát.

## Đối chiếu trước thay đổi · 12/12/2026

Theo [kế hoạch dev](https://github.com/Vinh5905/blog-infra/blob/main/docs/ke-hoach-hoan-thien-dev.md), đây là chặng 2 sau DR. Bảng đọc từ manifest tại GitOps #51. Cần so với cụm đang chạy trước khi thay đổi.

| Application | Policy khai báo trong Git | Cần kiểm |
|---|---|---|
| platform-root-dev, blogapp-dev | automated enabled, selfHeal bật, prune tắt | Đúng SHA main, không ghi đè replica HPA và selector Rollouts |
| platform-certificates-dev, platform-ingress-dev, platform-metrics-dev, platform-namespaces-dev | Cùng policy trên | Phạm vi drift được tự sửa |
| platform-storage-dev, platform-rollouts-dev, platform-monitoring-config-dev, platform-cluster-autoscaler-dev | Cùng policy trên | Kiểm version và trạng thái sau sync |
| blogapp-dev-config | Chưa khai báo automated | Xác định thứ tự config, secret và migration trước khi quyết định |
| platform-monitoring-dev, platform-alloy-dev, platform-loki-dev, platform-tempo-dev | Chưa khai báo automated | Rà từng chart, PVC, rủi ro nâng cấp và rollback |

Root có thể đồng bộ định nghĩa Application con trong khi Application con vẫn chờ sync workload. Cần ghi riêng hai kết quả. Kiểm tra chỉ đọc trên context dev:

~~~sh
kubectl -n argocd get applications.argoproj.io -o 'custom-columns=NAME:.metadata.name,AUTO:.spec.syncPolicy.automated.enabled,HEAL:.spec.syncPolicy.automated.selfHeal,PRUNE:.spec.syncPolicy.automated.prune,SYNC:.status.sync.status,HEALTH:.status.health.status,REV:.status.sync.revision'
~~~

Nếu cột AUTO trống, xem cả object syncPolicy. Bài nghiệm thu cần lưu GitHub delivery, revision, thời điểm và kết quả operation. Thử polling, self-heal và đánh giá prune riêng. Kiểm lại delivery sau khi đưa ứng dụng qua Cloudflare. Giữ manual promotion của Green.

## Lịch sử triển khai nền tảng

**Mốc 12/12/2026.** [Cluster Autoscaler](cluster-autoscaler.md) đã được triển khai qua platform root. Auto-sync cấu hình, promote Green và quyết định tăng giảm worker thuộc ba cơ chế độc lập. Các ID worker và bước apply dưới đây ghi lại đợt triển khai ban đầu.

Cập nhật 02/12/2026. [PR #9](https://github.com/Vinh5905/blog-gitops/pull/9), head `eeb9df475388b9676431587081a7ce744b1b4977`, đã qua review/CI và được người vận hành merge thành SHA `046ec22cf6eac1d3e1eea3f9e72903279dd3eb6e`. Người vận hành đã bootstrap root, xác nhận bảy Application có enabled true/selfHeal true/prune false và monitoring vẫn manual. Sau khi cập nhật AppProject còn thiếu, namespaces đã Synced/Healthy; monitoring OutOfSync/Missing đúng trạng thái chưa triển khai. Chặng bật auto-sync đã hoàn tất theo bằng chứng hiện có.

## Thứ tự công việc

Sau khi nghiệm thu kubelet CSR approver, chặng kế tiếp là auto-sync cho root và các Application nền tảng đã nghiệm thu. Monitoring tiếp tục manual trong khi chuẩn bị. Chưa chuyển sang triển khai monitoring trước khi hoàn tất chặng policy này.

## Phạm vi dự kiến

- `bootstrap/dev/root-application.yml`: platform-root-dev.
- `platform/applications/dev/platform-certificates-dev.yml`.
- `platform/applications/dev/platform-ingress-dev.yml`.
- `platform/applications/dev/platform-metrics-dev.yml`.
- `platform/applications/dev/platform-namespaces-dev.yml`.
- `platform/applications/dev/platform-rollouts-dev.yml`.
- `platform/applications/dev/platform-storage-dev.yml`.

Thêm `spec.syncPolicy.automated` với enabled true, selfHeal true, prune false. Giữ nguyên syncOptions hiện có: ingress CreateNamespace=true, rollouts CreateNamespace=true và ServerSideApply=true. Không thay chart version, IAM role, storage class hoặc cấu hình workload.

`platform-monitoring-dev.yml` giữ policy manual và các syncOptions ServerSideApply/RespectIgnoreDifferences. Root auto-sync cập nhật định nghĩa Application monitoring trong Git, nhưng Application con vẫn cần manual sync để triển khai workload của nó.

## Bootstrap policy của root

Root theo dõi `platform/applications/dev`, không theo dõi file định nghĩa chính nó trong `bootstrap/dev`. Sau merge, phải apply lại root manifest từ SHA đã merge một lần để bật policy root. Từ đó root tự áp dụng policy của các Application con trong phạm vi trên. AppProject mới vẫn cần bootstrap riêng theo mô hình hiện tại.

Webhook chỉ yêu cầu refresh; automated policy mới thực hiện sync khi OutOfSync. Promote của blue-green vẫn manual theo cấu hình Rollout. Terraform/Ansible không nằm trong luồng auto-sync này.

## Kiểm tra sau khi người vận hành thêm code

Review diff đúng bảy manifest, giữ thay đổi dở `charts/blogapp/values.yaml` và docs local ngoài commit source. Sau PR/CI/merge và bootstrap root, đối chiếu live policy enabled/selfHeal/prune của root và sáu Application; xác nhận monitoring vẫn manual. Không ghi nhận đã bật live chỉ dựa vào code.

## Review lần thêm code đầu tiên

- Người vận hành đã tạo nhánh `feat/platform-auto-sync`. Index có sáu manifest thay đổi, chưa đủ bảy file trong phạm vi.
- YAML đã parse thành công, không có key trùng hoặc syncPolicy đặt ngoài spec. Sáu Application đã thêm đúng enabled true/selfHeal true/prune false; ingress còn giữ CreateNamespace=true.
- `platform-rollouts-dev.yml` chưa thêm automated; vẫn chỉ có syncOptions CreateNamespace=true và ServerSideApply=true. Cần người vận hành bổ sung.
- `git diff --cached --check` báo trailing whitespace tại dòng 53 của `platform-certificates-dev.yml`. Chuỗi lệnh có && dừng ở bước này; chưa coi là đã commit/push thành công.
- Monitoring vẫn manual. Thay đổi dở `charts/blogapp/values.yaml` chưa staged; docs local cũng chưa staged. Chỉ hướng dẫn sửa, không tự sửa manifest source.

## Review sau khi sửa và push

- Đã đủ đúng bảy manifest trên nhánh feat/platform-auto-sync; remote head trùng local head `eeb9df475388b9676431587081a7ce744b1b4977`, ahead main một commit và không behind tại thời điểm mở PR.
- Parse YAML từ commit bằng loader bắt key trùng: thành công. Tất cả bảy Application có enabled true/selfHeal true/prune false dưới spec.syncPolicy.
- So sánh cấu trúc YAML với main sau khi bỏ phần automated mới thêm: không có thay đổi khác. SyncOptions, chart versions, namespace, IAM và cấu hình workload được giữ nguyên; monitoring vẫn manual.
- `git diff origin/main...HEAD --check` thành công. Thay đổi dở chart values và docs local không nằm trong PR.
- [GitOps CI run 46734838102](https://github.com/Vinh5905/blog-gitops/actions/runs/46734838102) hoàn tất thành công, Helm render gate pass trên đúng head. Không có finding cần sửa trong review phạm vi policy. Sau review, PR đã merge thành SHA nêu trên; chưa ghi nhận apply root hoặc sync trong cluster.

## Kích hoạt sau merge

Đã đọc lại root, sáu Application nền tảng và monitoring từ GitHub tại SHA `046ec22cf6eac1d3e1eea3f9e72903279dd3eb6e`: bảy policy automated đúng, monitoring vẫn manual. Hướng dẫn người vận hành apply root từ raw URL pin SHA này trên control plane. Sau đó chỉ chờ operation của root tới SHA mới và Succeeded, không gửi operation sync thủ công để nghiệm thu root tự reconcile. Bước xác nhận cuối là bảng live policy/health của tám Application; đang chờ output thực tế.

## Kết quả live và thiếu AppProject bootstrap

- Output người vận hành xác nhận root, certificates, ingress, metrics, namespaces, rollouts, storage đều AUTO true/SELFHEAL true/PRUNE false. Root và năm Application con Synced/Healthy; namespaces OutOfSync/Healthy. Monitoring không có automated policy, Unknown/Unknown.
- Read-only SSM Command `b63043cb-d81f-4c8f-b4ac-dfdf40eff9b9`, Success/rc=0, xác nhận namespaces đã thực sự tạo operation với initiatedBy.automated=true tới SHA merge, nhưng đang retry vì Namespace monitoring không được project platform-dev cho phép.
- Live platform-dev chỉ whitelist Namespace blogapp-dev; file trong Git đã có thêm monitoring. Live monitoring-dev AppProject chưa tồn tại; monitoring Application có InvalidSpecError: Application referencing project monitoring-dev which does not exist.
- Đây là thiếu cập nhật bootstrap AppProject, không phải auto-sync tắt hoặc monitoring Unknown do manual. Root chỉ theo dõi platform/applications/dev, không theo dõi projects.
- Đang hướng dẫn người vận hành apply hai file projects/platform-dev.yml và projects/monitoring-dev.yml từ SHA merge, rồi refresh và kiểm tra lại. Chưa apply từ agent, chưa ghi nhận hai Project đã được cập nhật. Giữ monitoring workload manual; chưa nghiệm thu namespaces sync thành công sau khi sửa quyền.

Kết quả tiếp theo do người vận hành cung cấp: platform-namespaces-dev Synced/Healthy, platform-monitoring-dev OutOfSync/Missing. Lỗi quyền Namespace và thiếu monitoring Project đã được xử lý theo hướng dẫn; monitoring vẫn manual. Không còn coi trạng thái Unknown/Unknown trước đó là kết quả hiện tại. Chưa cài monitoring workload hoặc thực hiện thử nghiệm drift riêng cho self-heal.

## Điểm tiếp tục monitoring

Đọc AWS xác nhận ASG 1b min 1/desired 1/max 2 và chỉ còn worker gốc i-004b4a51a3a53758e trong nhóm. Rule SG TCP 9100 cho node-exporter hiện chưa có trên worker/control plane. File local infra terraform/environments/dev/foundation/monitoring-sg.tf đã có đúng hai egress và hai ingress theo SG nhưng còn untracked; cần đưa qua PR/CI/plan trước apply. Grafana chart tham chiếu Secret monitoring-grafana-admin trong namespace monitoring; việc chuẩn bị Secret và triển khai stack là các bước tiếp theo, chưa ghi nhận đã hoàn thành.

Tiến độ tiếp theo: người vận hành đã commit/push monitoring-sg.tf trên nhánh feat/monitoring-node-exporter-access, head `2ad59ecc37b8b7fc734f62006c80c396d362e634`. Đã mở [infra PR #12](https://github.com/Vinh5905/blog-infra/pull/12), đúng một file và không kèm thay đổi dở khác. Review xác nhận hai target SG worker/control plane, mỗi target có một worker egress và một ingress nhận từ worker, chỉ TCP 9100 và không dùng CIDR public. Fmt check, diff whitespace và Terraform validate của foundation đã đạt (validate cần chạy ngoài sandbox do provider không phản hồi trong sandbox). Ba gate Terraform/Ansible/Checkov đang chạy; chưa plan/apply thay đổi.

Kết quả CI cuối trên đúng head: Terraform validation gate ([run 46737667702](https://github.com/Vinh5905/blog-infra/actions/runs/46737667702)), Ansible syntax gate ([run 46737667569](https://github.com/Vinh5905/blog-infra/actions/runs/46737667569)) và Checkov Terraform gate ([run 46737667706](https://github.com/Vinh5905/blog-infra/actions/runs/46737667706)) đều success. PR mergeable/clean; không có finding cần sửa trong phạm vi bốn rule. Chưa merge, chưa plan/apply; tiếp theo chờ người vận hành merge rồi review saved plan foundation.

Đã xác nhận qua GitHub API: infra PR #12 được merge thành `6b60a2757bcb6c130694fbc6931670f0fac8e46d`, main trỏ đúng SHA này. Đọc metadata backend local xác nhận S3 bucket blogapp-dev-tfstate-947856326077-ap-southeast-1, key dev/foundation.tfstate, region ap-southeast-1, encrypt/use_lockfile true và allowed_account_ids chỉ 947856326077. File dev.tfvars foundation đã tồn tại với account/region/AZ/domain/RDS inputs. Đang hướng dẫn người vận hành fast-forward nhánh hiện tại, dùng profile blogapp-dev và tạo full saved plan foundation monitoring-node-exporter.tfplan; kỳ vọng bốn rule add, chưa coi là đã có plan hoặc đã apply.

Người vận hành đã tạo saved plan, báo 4 add/0 change/0 destroy. Review trực tiếp JSON của monitoring-node-exporter.tfplan xác nhận đúng bốn managed-resource creates, TCP 9100, không có IPv4/IPv6 CIDR; egress từ worker SG sg-07fac96f4676e2884 tới chính nó/control-plane SG sg-09b8fc74703b2d07d và ingress tương ứng từ worker SG. Variables đúng account 947856326077, region ap-southeast-1. SHA256 plan `f66a3af013a5ee34ce279f0a219eb3b8bf7840bc58d7b73fc261afa322e459d6`. Đã review đạt, đang hướng dẫn apply đúng saved plan; chưa ghi nhận apply hoàn tất.

Người vận hành đã cung cấp Apply complete: 4 added, 0 changed, 0 destroyed. Phần rule mạng monitoring đã apply theo bằng chứng này. Chuyển sang [triển khai monitoring](monitoring-dev.md): chuẩn bị bootstrap Secret Grafana, sync chart rồi kiểm Pod/PVC/targets; monitoring vẫn manual.
