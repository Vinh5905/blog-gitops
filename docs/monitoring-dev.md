# Triển khai monitoring dev

**19/12/2026** · Truy cập [Grafana](https://grafana-dev.todicode.tech) qua [Access và Tunnel](cloudflare-tunnel-dev.md). Phương án ALB cho dashboard và hostname webhook cũ trong nhật ký đã được thay thế.

**Nghiệm thu đến 12/12/2026.** Các phần bên dưới lưu nhật ký theo ngày. Những bước chờ thực hiện trong nhật ký cũ chỉ phản ánh thời điểm ghi.

| Tín hiệu | Cách đối chiếu |
|---|---|
| Metrics | PodMonitor thu bốn Java service. [Overview](blogapp-dashboard.md) có sáu panel. [HPA](gateway-hpa-bluegreen.md) dùng CPU theo request, khác Process CPU của JVM. |
| Logs và traces | Alloy thu log cho Loki và nhận OTLP cho Tempo. Đã đối chiếu cùng trace ID giữa Gateway và backend ở cả hai chiều trên Grafana. |
| Alerts | Ba rule, 29 kịch bản promtool. [Bài thử thật](metrics-alert-drill.md) xác nhận mất scrape PostService và Slack FIRING/RESOLVED. Hai rule 5xx và latency chưa được chứng minh bằng bài này. |
| Sau scale-in | [Hai worker](cluster-autoscaler.md) và một control plane. Alloy, Node Exporter đều 3/3 sau khi cập nhật số node. Monitoring Synced/Healthy. |

## Nhật ký từ 02/12/2026

## Đầu ra phục vụ vận hành và hồ sơ dự án

Theo yêu cầu tiếp tục ngày 02/12, triển khai theo các chặng có tiêu chí nghiệm thu:

1. Nền metrics: stack chạy qua GitOps, Pod Ready/PVC Bound, targets kubelet/node-exporter/kube-state-metrics UP; truy cập dashboard qua đường quản trị, dữ liệu còn sau khi tạo lại Pod sử dụng PVC.
2. Metrics ứng dụng: expose/scrape endpoint nội bộ, dashboard RED (request rate, error rate, latency với histogram phù hợp), JVM và connection pool; dashboard JSON được quản lý trong Git. Dashboard cluster theo tài nguyên và áp lực sử dụng.
3. Alert có thể xử lý: chọn một số triệu chứng như service mất khả dụng, lỗi HTTP tăng, latency tăng hoặc PVC gần đầy; rule có thời gian for, severity, service/environment, dashboard và runbook; nghiệm thu cả firing, thông báo nhận được và resolved. Ngưỡng ban đầu phải được giải thích/điều chỉnh theo tải demo, không coi là SLO đã đo.
4. Log/trace: Alloy thu log tới Loki và nhận OTLP gửi Tempo, Java instrumentation/context propagation và correlation trace ID; nghiệm thu một request gateway-backend-database và tra log theo trace ID. Alloy không tự tạo span ứng dụng khi chưa instrument.
5. Hồ sơ: cấu hình/chart versions trong Git, bằng chứng targets/dashboards/alert/correlation và runbook cho một sự cố có kiểm soát. Chỉ ghi kết quả đã chứng minh vào CV, chưa gọi mô hình dev một replica/control plane đơn là HA production.

Đối chiếu: https://prometheus.io/docs/practices/instrumentation/ ; https://prometheus.io/docs/practices/alerting/ ; https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/

Kiểm tra AWS đầu chặng tiếp tục xác nhận hai EC2 cố định và RDS vẫn stopped, hai ASG min/desired 0 và trống, không suspended process. Đang hướng dẫn người vận hành bật lại bằng CLI; chưa có thao tác start hoặc sửa source từ agent trong lượt hướng dẫn này.

Sau khi người vận hành bật lại: đã xác nhận RDS available, EC2 cố định running/SSM Online, hai ASG min/desired 1 và worker mới ở 10.10.10.239/10.10.11.241 InService. Cả ba Node Ready, Calico Ready, client/serving CSR của hai worker tự approved/issued, hai ALB targets healthy. Snapshot gần nhất vẫn có Argo và một số backend đang khởi động, EBS CSI controller 0/2; chờ các thành phần này Ready trước khi sync monitoring. App health cache từ trước lần tắt chưa phải bằng chứng phục hồi workload. Agent chỉ kiểm tra trạng thái và cập nhật docs, không thay source hoặc tự sync monitoring.

## Phần đã sẵn sàng

- GitOps Application platform-monitoring-dev, project monitoring-dev, chart kube-prometheus-stack 94.2.2, release monitoring, namespace monitoring.
- Project đã bootstrap, namespace đã được platform-namespaces-dev tạo và Synced/Healthy. Application monitoring hiện OutOfSync/Missing.
- Infra PR #12 đã merge SHA 6b60a2757bcb6c130694fbc6931670f0fac8e46d. Saved plan được review đúng bốn rule SG TCP 9100 nội bộ. Người vận hành đã cung cấp Apply complete: 4 added, 0 changed, 0 destroyed.
- Read-only SSM check 6f966522-0c0d-4c8d-b628-acf189e6cbc5 Success/rc=0: namespace monitoring Active, StorageClass gp3 dùng ebs.csi.aws.com, WaitForFirstConsumer, reclaim Delete. Secret monitoring-grafana-admin chưa tồn tại.
- Đã tải và render chart bằng đúng values local, include CRDs và skip tests; Helm thành công, 116 resources, 10 CRDs. Đối chiếu loại/tên tài nguyên cluster và namespace với project: không có lỗi phạm vi. Chỉ kiểm tra cấu trúc render, chưa phải server-side validation trên cluster.
- Chart tải từ release chính thức có SHA256 2bf503ea4e5539ad04b86e179ccefe072374b8bb1a906c488f0393219fe0728e. Trình đọc UTF-8/BaseLoader được dùng để tránh khác biệt YAML 1.1 khi đọc CRD enum chứa dấu bằng; không sửa source để render.

## Secret quản trị Grafana

Deployment render tham chiếu Secret monitoring-grafana-admin, hai key admin-user và admin-password. Đây là credential bootstrap do người vận hành quản lý, bên ngoài Helm release; không dùng mặc định admin/admin. Hướng dẫn tạo Secret qua Python getpass đọc ẩn từ terminal trong session SSM control plane, gửi JSON stringData tới kubectl create -f - qua stdin; không đưa mật khẩu vào tham số command hoặc log. Agent chưa đọc, tạo hoặc thay mật khẩu.

## Script bootstrap trong Git

Người vận hành đã push .gitattributes, scripts/bootstrap-grafana-secret.py và scripts/deploy-monitoring-dev.sh, head f90250ba292cc7f0273e0d8616f9c361f74bd6be. Đã mở [PR #10](https://github.com/Vinh5905/blog-gitops/pull/10), chỉ đúng ba file; thay đổi dở chart values/docs không nằm trong PR.

Python AST, bash -n, committed shell LF và diff whitespace đều đạt. [CI run 46913582662](https://github.com/Vinh5905/blog-gitops/actions/runs/46913582662) Helm render gate success trên đúng head; gate này không kiểm thử hành vi rerun script triển khai.

Finding P2 của phiên bản đầu đã được người vận hành sửa và push thành head `f1ea1c6d2e8aee803115698e2315e852d0e47efd`: script thêm run ID vào operation.info, chờ status.operationState.operation.info[0].value trùng ID, rồi mới chờ phase Succeeded. Đã đối chiếu schema Argo CD v3.6.1 xác nhận Operation.Info và OperationState.Operation được hỗ trợ. Review commit mới xác nhận thứ tự chờ đúng, Python AST/bash syntax/committed LF/whitespace pass và vẫn chỉ có ba file trong PR.

[CI run 46915343477](https://github.com/Vinh5905/blog-gitops/actions/runs/46915343477) Helm render gate success trên head đã sửa; PR #10 mergeable/clean, không còn finding cần sửa trong phạm vi review. CI này không kiểm thử tương tác nhập mật khẩu hoặc operation transition thật. Chưa merge PR, chưa chạy bootstrap/sync monitoring; agent chỉ review và cập nhật docs, không sửa manifest/script source hoặc tạo credential.

Đã xác nhận PR #10 merge thành SHA `bcbb2ed0788faf0287b1518fefc35ae68406c511`, main trỏ đúng SHA này tại lần kiểm tra. Chưa chạy bootstrap/deploy monitoring.

## RBAC và security context của chart đã kiểm tra

Render lại chart 94.2.2 với values hiện có, kiểm tra tài nguyên được sinh, chưa coi là cấu hình live:

- AppProject monitoring-dev giới hạn repo chart, destinations monitoring/kube-system và các kind cluster được phép. Đây là quyền Argo triển khai, tách biệt RBAC của Pod.
- Chart tạo ServiceAccount, ClusterRole/ClusterRoleBinding cho Prometheus, Operator, kube-state-metrics, Grafana sidecar và admission hooks; admission có thêm Role/RoleBinding. Các binding được kiểm tra trỏ role của monitoring, không bind cluster-admin.
- Prometheus có get/list/watch tài nguyên discovery và get metrics; Operator có quyền ghi StatefulSet/config/Secret phục vụ reconcile. Kube-state-metrics đọc nhiều loại tài nguyên, bao gồm list/watch Secrets trong mặc định chart. Không mô tả toàn stack là chỉ có quyền đọc metrics.
- Grafana hiện được cấp ClusterRole get/list/watch ConfigMap và Secret qua sidecar. Đây là quyền rộng toàn cluster; dự kiến thu hẹp về namespace monitoring trong bước cấu hình, chưa sửa source hoặc áp dụng thay đổi này. Đã kiểm tra dependency values hỗ trợ rbac.namespaced và sidecar dashboards/datasources searchNamespace/resource.
- Grafana chạy non-root UID/GID/fsGroup 472; container Grafana và hai sidecar có allowPrivilegeEscalation false, drop ALL, readOnlyRootFilesystem true, RuntimeDefault; initChownData tắt nên không có init container chown root trong render hiện tại.
- Operator và kube-state-metrics chạy non-root UID/GID 65534, drop ALL, không privilege escalation, root filesystem read-only. Prometheus và Alertmanager CR có Pod security context non-root UID 1000, group/fsGroup 2000, RuntimeDefault; container thực tế do Operator tạo cần đối chiếu sau deploy.
- node-exporter là ngoại lệ thu thập host: hostNetwork/hostPID true và mount host /proc,/sys,/; vẫn non-root 65534, drop ALL, allowPrivilegeEscalation false, readOnlyRootFilesystem true, RuntimeDefault, automount token false. Không áp cùng một restricted PodSecurity profile cho mọi exporter mà bỏ qua nhu cầu quan sát host.

## Trình tự triển khai tiếp theo

1. Người vận hành đặt và lưu mật khẩu quản trị, tạo Secret trên namespace monitoring.
2. Full sync platform-monitoring-dev với chart revision 94.2.2 để chạy cả admission hooks và cài CRDs/operator/workloads.
3. Chờ operation Succeeded, kiểm tra Pod/PVC; kỳ vọng Grafana PVC 2Gi, Prometheus 10Gi và Alertmanager 2Gi được provision qua EBS CSI theo scheduling của từng Pod.
4. Kiểm tra Prometheus targets, mở Grafana qua đường quản trị và xác nhận dashboards trước khi bật auto-sync monitoring. Tiếp theo mới thêm scrape metrics ứng dụng, alert, Loki/Tempo/Alloy theo kế hoạch chung.

## Phương án dashboard qua ALB trước khi chuyển sang Tunnel (lịch sử)

Người vận hành muốn dashboard có tên miền như ví dụ Argo CD của giảng viên. Đề xuất cho dev: argocd.dev.blogapp.todicode.tech và grafana.dev.blogapp.todicode.tech. Đây là tên dự kiến, chưa tạo DNS/certificate/Ingress.

Tái sử dụng ALB HTTPS hiện có -> Traefik NodePort 30080 -> Service theo Host/Ingress. Cần DNS trỏ đúng ALB, ACM certificate bao phủ từng hostname, Ingress đúng service và login/quyền truy cập. Terraform hiện chỉ cấp certificate cho app_domain_name dev.blogapp.todicode.tech; certificate đó không tự bao phủ hai hostname mới. Có thể bổ sung certificate/SAN trên listener hiện có theo thiết kế được review.

Hiện Argo ingress trong blog-infra chỉ expose Exact /api/webhook trên dev.blogapp.todicode.tech, chưa expose UI qua hostname riêng. Thay đổi Argo do Ansible/Helm values infra sở hữu; Grafana ingress do GitOps monitoring values sở hữu; DNS/certificate/ALB do infra hoặc chủ DNS thực hiện. Giữ endpoint webhook hiện hành hoạt động khi thêm UI route.

Sau khi stack Ready và targets/dashboards được kiểm tra nội bộ, hoàn thiện truy cập HTTPS Argo/Grafana, xác nhận login và quyền Viewer cho người xem phù hợp. Prometheus/Alertmanager giữ đường quản trị nội bộ qua SSM, không đưa mọi UI ra public mặc định. Chưa bật SSO hoặc ghi nhận domain mới đã truy cập thành công.

Chưa ghi nhận Secret đã được tạo hoặc stack đã được sync/Ready. Việc restore PVC, renewal CSR tới hạn và mọi tình huống failover không được suy ra từ kết quả render chart.

## Tạm nghỉ và tắt dev

Người vận hành yêu cầu tắt dev trước khi chạy bước Secret/sync monitoring. Kiểm kê trước shutdown không có monitoring Pod hoặc VolumeAttachment; lần kiểm tra metadata Secret vẫn chưa có monitoring-grafana-admin. Hai worker đã được drain/thu hồi, cả hai ASG min/desired về 0 và trống; EC2 control plane/automation cùng RDS đã được xác nhận stopped. Khi bật lại, tiếp tục từ bước tạo bootstrap Secret Grafana; chưa đánh dấu monitoring đã deploy. Chi tiết ở docs/dev-power-state.md trong repo blog-infra.

## Bước hướng dẫn sau merge bootstrap

Đã đối chiếu remote main vẫn là bcbb2ed0788faf0287b1518fefc35ae68406c511. Hướng dẫn người vận hành bổ sung grafana.rbac.namespaced=true, sidecar dashboards/datasources searchNamespace=monitoring và resource=configmap trước khi deploy. Mục tiêu thu hẹp quyền sidecar về namespace monitoring; không khẳng định Role không còn quyền Secret vì template RBAC của chart vẫn có thể cấp quyền ConfigMap/Secret trong namespace đó. Chưa sửa manifest, chưa commit/push thay người vận hành, chưa chạy bootstrap/sync hoặc tạo credential. Sau khi thay đổi được review/merge mới chạy hai script bootstrap từ commit đã merge trên control plane.

## Review PR #11: phạm vi Grafana

Người vận hành push head 9474d8a6dddecdc84f437a96af6c7589f30e7d2c. Đã mở https://github.com/Vinh5905/blog-gitops/pull/11, chỉ một manifest monitoring. Render chart chính thức 94.2.2 (SHA256 đã đối chiếu) xác nhận Grafana chỉ còn Role/RoleBinding monitoring, không còn ClusterRole/ClusterRoleBinding tương ứng. Finding cần sửa trước merge: hai key resources: configmap phải là resource: configmap. Phiên bản push vẫn sinh RESOURCE=both; render bản sửa trong bộ nhớ sinh RESOURCE=configmap cho cả hai sidecar, NAMESPACE=monitoring. Không sửa source, không sync cluster; hướng dẫn người vận hành sửa hai key rồi commit/push vào cùng PR.

## PR #11 đã sửa và review đạt

Head mới a4661ad01d046cfbe97e0d88a9faf084caaa127b khớp remote PR. Cả hai key đã sửa thành resource: configmap. Render lại chart chính thức 94.2.2 với committed values: 116 resources; cả hai sidecar NAMESPACE=monitoring/RESOURCE=configmap; Grafana chỉ có Role/RoleBinding namespace monitoring, admin Secret references giữ nguyên. Role template vẫn có quyền ConfigMap/Secret nội bộ namespace; không diễn giải resource=configmap là xóa quyền Secret khỏi Role. Diff whitespace pass. Helm render gate https://github.com/Vinh5905/blog-gitops/actions/runs/46921101772/job/143602469374 success; PR open, mergeable/clean, chỉ một file. Không còn finding cần sửa trong phạm vi thay đổi. Đã cập nhật mô tả PR, chưa merge hoặc deploy; chờ người vận hành merge để hướng dẫn bootstrap/sync.

## PR #11 đã merge, hướng dẫn deploy

Đã kiểm tra GitHub: PR #11 merged, main/merge SHA 8115890b381b339d00f69d7bd2d08ceb28b59d58. Hai script bootstrap/deploy trên commit này có blob khớp phiên bản đã review. Hướng dẫn người vận hành mở SSM trực tiếp control plane, chờ root auto-sync cập nhật grafana.rbac.namespaced=true và hai sidecar resource=configmap trong Application, tải hai script từ commit cố định vào cùng mktemp directory rồi chạy deploy-monitoring-dev.sh bằng sh. Script hỏi mật khẩu ẩn trực tiếp terminal (tối thiểu 12 ký tự) nếu Secret chưa tồn tại, giữ Secret nếu đã có; sync chart và in App/Pods/PVC. Chưa có kết quả chạy thực tế, chưa đánh dấu deployed/Ready, agent chưa tạo credential hoặc mutate cluster trong lượt này.

## Sự cố sync CRD khi chạy script lần đầu

Read-only SSM 900e84c0-0588-4954-af85-9f2d1682d5dd xác nhận monitoring sync Failed do CRD metadata.annotations vượt 262144 bytes; Prometheus/Alertmanager CR không tạo được vì CRD thiếu. Grafana 3/3 Ready, PVC 2Gi Bound; operator/KSM/3 node-exporters Ready, Secret admin tồn tại (chỉ đọc tên, không đọc giá trị). Script vẫn chờ phase Succeeded với timeout 600s dù operation Failed.

SSM 011e8c2d-6c10-4a72-9c5d-db961f677dea xác nhận spec.syncPolicy.syncOptions có ServerSideApply=true/RespectIgnoreDifferences=true, nhưng status.operationState.operation.sync là {}. Đối chiếu code Argo v3.6.1 controller/sync.go cho thấy controller dùng syncOp.SyncOptions để bật SSA/RespectIgnoreDifferences; patch operation.sync:{} trong script không truyền options của Application. Đây là lỗi script hướng dẫn, không phải cần xóa CRD/PVC hoặc tạo lại mật khẩu. Hướng dẫn dừng lệnh wait bằng Ctrl+C rồi gửi operation mới có đầy đủ syncOptions và run ID. Cần lưu bản sửa payload script vào repo, đồng thời cải thiện wait để báo lỗi sớm khi phase Failed/Error. Không tự sửa source hoặc gửi operation thay người vận hành.

Nguồn đối chiếu: https://github.com/argoproj/argo-cd/blob/v3.6.1/controller/sync.go ; https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#server-side-apply . Chưa kiểm chứng recovery thành công, không khẳng định stack monitoring đã hoàn tất.

## Operator chưa tạo StatefulSet sau khi CRD được sửa

SSM read-only a863bcc5-9526-4217-9e27-721e1d01953b: cả 10 monitoring CRD Established=True; Prometheus và Alertmanager CR đã tồn tại, paused=false, chưa có conditions/StatefulSet/Pod tương ứng. Operator 1/1 Ready nhưng log có nhiều TLS handshake errors; không lấy riêng các dòng TLS để kết luận nguyên nhân.

SSM 00545129-7d56-477e-8b51-9ba5c435c21a lấy log khởi động đã lọc xác nhận khi Operator start, API resources prometheuses/prometheusagents/alertmanagers/thanosrulers/scrapeconfigs chưa installed; chỉ thấy kubelet_endpoints controller start. Đây là trạng thái deploy dở do sync CRD trước đó thất bại. Hướng dẫn người vận hành restart duy nhất deployment monitoring-kube-prometheus-operator sau khi CRD Established, chờ rollout và xem Pod/PVC/App. Chưa restart thay người vận hành, chưa đánh dấu recovery thành công; không xóa CRD/Secret/PVC và không thay TLS config theo suy đoán. Nếu còn lỗi sau restart tiếp tục đọc reconcile logs thay vì tăng timeout.

## Workload đã Ready, operation trước vẫn Failed

Người vận hành restart Operator thành công. Output xác nhận 8 Pod monitoring Ready, cả ba PVC Bound (Grafana 2Gi, Prometheus 10Gi, Alertmanager 2Gi). SSM read-only 1a7ad13f-5202-45ca-91c7-baa92bae409a xác nhận Application Synced/Healthy, không có conditions/current operation; operation trước finishedAt 2026-12-02T16:30:40Z Failed, trong khi health Healthy chuyển lúc 16:32:03Z. Hai resource Prometheus/Alertmanager đã serverside-applied/Synced nhưng operation ghi phase Failed trước khi workload phục hồi. Không thấy failed admission Job trong snapshot; chưa coi full sync hooks hoàn tất. Hướng dẫn full sync mới với hai syncOptions và run ID, chờ đúng operation mới rồi Succeeded để xác nhận cả chu kỳ/hook. Chưa gửi operation thay người vận hành, chưa khẳng định Prometheus targets UP hoặc dashboard dữ liệu đã nghiệm thu.

## Nghiệm thu sync và targets nền metrics

Người vận hành cung cấp platform-monitoring-dev Synced/Healthy/Succeeded, message successfully synced (no more tasks). Read-only SSM c059d8b3-c845-40e9-bca6-d1f35d831814 xác nhận Prometheus API success, 22/22 active targets UP, không có down target: apiserver 1, coredns 2, kube-state-metrics 1, kubelet 9, Grafana 1, Alertmanager 2, Operator 1, Prometheus 2, node-exporter 3. Kubelet 9 là các endpoint scrape trên 3 Node, không phải 9 Node. Các control-plane components bị disable theo values chưa được coi đã scrape.

Grafana Service monitoring-grafana có ClusterIP 172.30.38.170 port 80 tại thời điểm kiểm tra. Hướng dẫn mở SSM port forwarding từ máy Windows qua control plane i-0d771914a601b65ce tới Service này, localPort 13000, truy cập http://127.0.0.1:13000 với admin/mật khẩu đã bootstrap; chưa đọc mật khẩu. Chưa tạo public domain, chưa xác nhận đăng nhập/dashboard hiển thị dữ liệu từ người vận hành. Còn bản sửa script truyền syncOptions cần được lưu/push/review trong repo; chưa kiểm tra commit mới. Các bước sau: xác nhận dashboard, persistent data khi tái tạo Pod, metrics ứng dụng/alerts, rồi logs/traces và domain theo kế hoạch.

## Xác nhận dashboard Grafana từ người vận hành

Người vận hành cung cấp ảnh truy cập http://127.0.0.1:13000, đã đăng nhập Grafana và mở Kubernetes / API server. Các biểu đồ Work Queue Latency, Memory, CPU usage và Goroutines hiển thị series của 10.10.10.15:6443. Xác nhận luồng Prometheus scrape -> datasource Grafana -> dashboard hoạt động cho API server. Phần thời gian trước khi scrape bắt đầu trống không phải bằng chứng lỗi. Đây là metrics Kubernetes API server, không phải api-gateway-server hoặc metrics nghiệp vụ BlogApp. Không suy ra toàn bộ dashboard/alerts/logs/traces hoặc persistence recovery đã nghiệm thu từ ảnh này. Bước xem tài nguyên ứng dụng: dashboard Compute Resources theo namespace blogapp-dev; metrics RED/JVM của backend cần cấu hình riêng theo kế hoạch. Bản sửa script truyền syncOptions vẫn cần commit/push/review, chưa ghi nhận đã merge.

## Bước metrics ứng dụng sau dashboard Pod

Ảnh người vận hành xác nhận Kubernetes / Compute Resources / Pod namespace blogapp-dev, Pod userauthservice, CPU usage có dữ liệu so với request 0.1 core. Không kết luận lỗi từ panel CPU Throttling No data; workload hiện không cấu hình CPU limit.

Đã đọc AGENTS/source baseline và áp dụng skill java-springboot để chuẩn bị hướng dẫn. Ba backend đã có micrometer-registry-prometheus, management port 9090, exposure health/info/prometheus; security chain chỉ permit health nên scrape không JWT sẽ bị chặn. Gateway có Actuator nhưng chưa có Prometheus registry và exposure chưa gồm prometheus. JWT filters không chặn request thiếu token trước bước authorization. Hướng dẫn thay đổi source tối thiểu: permit đúng /actuator/prometheus trong ba backend, thêm registry cho gateway, thống nhất exposure + application tag + HTTP histogram ở bốn application.properties. Chưa sửa source, chưa build/test/publish/deploy, chưa có ServiceMonitor backend; bước tiếp theo cần metrics Service/Pod discovery, selector phù hợp blue-green, quyền AppProject và review/test trước phát hành. Không mở management port bằng public Ingress.

Bản sửa deploy-monitoring-dev.sh truyền syncOptions đã có ở working tree GitOps nhưng chưa commit (git status xác nhận). Cải thiện fail-fast chờ operation và lưu bản sửa này vẫn là việc còn lại, không đánh dấu hoàn tất.

## Review source metrics ngày 03/12

Người vận hành đã thêm đúng 8 file trên feat/application-metrics: Gateway registry; 4 properties exposure/tag/histogram; 3 SecurityConfig permit exact prometheus endpoint trước anyRequest authenticated. XML/property/dependency checks và diff --check đạt; không sửa source thay người vận hành. Đã chạy verify.sh với PYTHON=python: 44 policy tests đạt, Gateway build success (1 context + 4 routes tests). Java mặc định 26 làm JaCoCo báo unsupported class file major version 70; userauthservice compile dừng vì thiếu Lombok-generated methods. Không suy ra đây là lỗi do metrics; chưa chạy lại với Java 17. Docker daemon không có nên chưa chạy Compose/smoke/HTTP metrics endpoint. Post/comment report sẵn trong target là kết quả cũ, không được tính cho lần này; verify đã dừng trước các module đó/frontend. Đã cập nhật source CHANGELOG factual/pending. Hướng dẫn commit/push source để PR CI dùng đúng Java 17; chưa mở PR khi nhánh chưa push, chưa publish/deploy images hoặc thêm ServiceMonitor. GitOps deploy script fix vẫn dirty/chưa commit, cần xử lý riêng.

## PR source metrics #17

Người vận hành push nhánh feat/application-metrics, head d0f90afaaba9b6bcb51d73eb758a2813e37c1976 khớp local HEAD. Đã mở https://github.com/Vinh5905/blog_app_microservices/pull/17 với đúng 9 file (8 source/config + CHANGELOG). Mô tả PR ghi rõ các kiểm tra local đạt và việc full verify bị chặn tại userauthservice trên Java 26, chưa có runtime HTTP metrics test. CI chưa xuất hiện check-runs ngay thời điểm tạo PR; đang theo dõi, chưa đánh dấu pass hoặc merge/publish/deploy.

## CI PR #17 và finding frontend

PR #17 vẫn open, head d0f90afaaba9b6bcb51d73eb758a2813e37c1976. Workflow pull_request chưa tạo run tại thời điểm kiểm tra. GitHub Status https://www.githubstatus.com/incidents/121bhnw0ptrb công bố Actions major outage/Webhooks delay. Đã dispatch đúng nhánh một lần, API 204, run 46932054700 kết thúc failure. Bốn Java verify JDK17, frontend test/build, Backend test gate, Gitleaks đều success. Sonar skip theo điều kiện manual feature branch, không dùng run này thay full PR checks. Trivy source gate fail tại Enforce Trivy policy; image scan/publish/GitOps PR bị skip.

Đọc artifact trivy-source-46932054700-1: blog-client react-router 6.30.6 HIGH CVE-2026-139998 (route matching ReDoS); FixedVersion 7.18.3 hoặc 8.3.1. Đối chiếu advisory maintainer GHSA-x8j4-g9rr-8j87 và npm registry: react-router-dom 7.18.3 phụ thuộc đúng react-router 7.18.3, React>=18/Node>=20 tương thích baseline. Source hiện chỉ BrowserRouter/Routes/Route/Link/useNavigate, ba path tĩnh. Thử npm install --save-exact react-router-dom@7.18.3 trong bản sao frontend tại TEMP (loại .env/node_modules/build/cache), npm test 2/2 pass, npm run build pass. Không sửa package.json/lock trong repo, chưa coi scan bản vá đã đạt. Hướng dẫn người vận hành copy lệnh nâng dependency + test/build + commit package files và CHANGELOG vào cùng nhánh; chưa merge PR. Đã cập nhật mô tả PR và source changelog factual/pending, không thêm suppression hoặc nới scan policy.

## Review commit 4977606 và bản vá đầy đủ React Router

Head PR #17 khớp 4977606420f2bf2084b793bfd6803d82d0ad40cb, manifest/lock cùng react-router-dom/react-router 7.18.3, loại @remix-run/router cũ, thêm cookie/set-cookie-parser đúng dependency. Npm ci/test 2/2/build trên repo thực tế pass, source file không bị sửa bởi agent. Đã dispatch đúng nhánh một lần cho head mới, run 46932873820: bốn Java verify/frontend/Backend test gate/Gitleaks success; Trivy source fail, image scan skip, Sonar manual skip. Pull_request run cũ 46932399232 cho head d0f90af xuất hiện trễ trong thời gian GitHub Actions/Webhooks outage; không tính run cũ cho head mới.

Artifact source của run mới hết CVE-2026-139998, nhưng React Router 7.18.3 còn HIGH CVE-2026-139995/139996 (FixedVersion 7.18.5 hoặc 8.5.1) và MEDIUM139994. Bản 7.18.3 đề xuất trước chưa đủ. Đã đối chiếu cả hai advisory maintainer và npm registry, chọn latest stable v7 tại thời điểm kiểm tra 7.18.7 (React>=18, Node>=20). Trong fixture TEMP, nâng đúng 7.18.7: 2 tests pass, build pass. Tải Trivy Windows 0.74.0 từ release chính thức, kiểm checksum zip 94c40e0696e4b907a74b7b2e1438d5d72ebaca83115817407f568a002d520842; quét frontend fixture với config repo, include-dev-deps/list-all-pkgs, empty ignore, loại node_modules/build: scan liệt kê router/dom 7.18.7, 0 HIGH/CRITICAL, 2 MEDIUM. Đây chỉ là frontend fixture scan, không thay full repo/image CI. Chưa sửa package.json/lock trong source. Đã sửa tiêu đề/mô tả PR theo scope metrics + router, cập nhật source CHANGELOG; hướng dẫn người vận hành copy lệnh nâng 7.18.7/test/build/commit/push vào cùng PR. Chưa merge/publish/deploy, không nới policy/suppression.

## Commit b188867 đã vá frontend, CI tự động còn chờ

Head mới b1888672b3c28b4800dfd1dd1936c3e5feb0386a khớp remote PR #17. Chỉ thay version router/dom 7.18.3 -> 7.18.7 cùng lockfile/checksum và optional peer metadata, cộng CHANGELOG. Diff whitespace đạt; manifest/lock cùng 7.18.7. Đã chạy lại Trivy 0.74.0 trên blog-client trong repo thực tế, include dev dependencies, bỏ generated node_modules/build, config repo + empty ignore: router/dom được nhận diện 7.18.7, 0 HIGH/CRITICAL. Báo cáo nằm TEMP blogapp-trivy-review-b3u98s44/source-b188867.json. Test/build của cùng bản 7.18.7 đã đạt trong fixture lượt trước; chưa giả định CI toàn repo/image đạt từ scan frontend.

Đã kiểm tra API PR và 20 Actions runs gần nhất nhiều lần: chưa có run cho head b188867 tại thời điểm đọc, PR open/mergeable nhưng blocked. Theo lựa chọn vừa giải thích cho người vận hành, không dispatch thêm workflow thủ công trên head này. Đã cập nhật mô tả PR theo final implementation metrics + router7.18.7 và giới hạn validation; chưa merge/publish/deploy. Full pull_request CI gồm Sonar/source/image scan còn là bước bắt buộc. GitHub incident 121bhnw0ptrb là bối cảnh sự cố Actions/Webhooks; chưa khẳng định nguyên nhân độc quyền cho từng event bị trễ.

## Đối chiếu nghi ngờ bộ lọc docs

Đã đọc lại backend-ci.yml và scripts/ci_changes.py. Workflow trigger pull_request -> main / push main / workflow_dispatch, không có paths-ignore hoặc paths filter ở trigger. Bộ lọc docs nằm trong job ci-changes sau khi workflow được tạo; Gitleaks và Classify CI inputs vẫn có job ngay cả khi chỉ docs. Gọi needs_ci với file diff origin/main..HEAD (11 file) trả true; diff HEAD^..HEAD gồm package manifests và docs trả true; docs-only false, riêng package.json hoặc lockfile đều true. Vì vậy bộ lọc docs không giải thích việc không có workflow run cho head mới.

GitHub Status cập nhật 2026-12-02T17:38:15Z (03/12 00:38:15 Việt Nam): đang triển khai fix sự cố Actions/Webhooks; một số workflow vẫn có thể trễ hoặc không start. Đây là bằng chứng phía dịch vụ phù hợp hiện tượng; không khẳng định đã có trace nội bộ GitHub cho riêng event PR #17. Không sửa workflow hoặc bộ lọc, không dispatch run mới.

## Đề xuất bảo vệ dashboard và Cloudflare (03/12, chưa triển khai)

Người vận hành hỏi phương án bảo vệ Argo/Grafana, các lựa chọn ngoài Cloudflare Zero Trust và bổ sung WAF phục vụ đồ án/CV. Đây là nghiên cứu/đề xuất, chưa chốt tên miền hoặc quyền truy cập, không cho phép tự deploy hay đổi DNS/source. Tên miền công khai không đồng nghĩa anonymous access; có thể dùng identity proxy hoặc giữ toàn bộ đường truy cập riêng.

Các lựa chọn: SSM port forwarding hiện dùng (không cần expose UI public, phù hợp đường quản trị dự phòng); VPN như Tailscale/WireGuard/AWS Client VPN nối private service; private ingress/internal LB cần SSM/VPN để vào; public HTTPS ingress với SSO/MFA/RBAC và giới hạn IP nếu phù hợp; Cloudflare Access + Tunnel để nhóm/giảng viên dùng browser theo identity. Tunnel là kết nối outbound, không tự thay Access/authentication; bật Access trước route publish và validate Access token để tránh bypass. Giữ quyền Argo/Grafana bên trong, tách quyền xem khỏi quyền sync/admin, không coi Access tự cấp quyền ứng dụng hay tự tạo SSO tích hợp hoàn chỉnh.

Đề xuất cho dev: website public -> Cloudflare proxied DNS/WAF/rate limit -> ALB HTTPS hiện có -> Traefik -> app; dashboard -> Cloudflare Access -> Tunnel connector -> ClusterIP Argo/Grafana, tránh expose thêm UI trên ingress ALB public. Prometheus/Alertmanager giữ nội bộ, SSM làm đường quản trị dự phòng. Cần bảo vệ origin ALB khỏi đường truy cập vòng qua Cloudflare khi thêm WAF; chỉ thêm DNS proxy chưa chứng minh origin được khóa. Không mặc định dùng global AOP với ALB hoặc Tunnel: AOP cần origin enforcement phù hợp, global certificate dùng chung mọi account, và Tunnel không dùng AOP.

Cập nhật 19/12 · Xem [route webhook riêng](github-webhook-dev.md). Host cũ và Ingress cũ đã gỡ. Không áp dụng ngoại lệ Access cho toàn bộ `/api`.

Lộ trình đề xuất sau metrics ứng dụng/alerts/logs-traces: Access+Tunnel cho dashboard, sau đó WAF + rate limit có phạm vi cho public web, cuối cùng Turnstile signup nếu cần. Turnstile bắt buộc validate token ở backend. Cloudflare Free Managed Ruleset không tương đương full Managed/OWASP Ruleset; theo bảng hiện tại Free có 1 rate limiting rule. Cần kiểm tra quota/identity provider/MFA khi triển khai. Universal SSL trên full zone chỉ root+subdomain một cấp; hostname nhiều tầng dự kiến trước đây cần đối chiếu zone/chứng chỉ trước khi chọn, không giả định ACM origin cert giải quyết TLS edge.

Bằng chứng phục vụ CV: identity được phép/không được phép, Viewer không có quyền sync/admin, kiểm tra bypass origin, WAF/rate-limit action và event tương ứng, policy/manifest/dashboard/runbook trong Git; chỉ ghi thành tích sau khi triển khai và nghiệm thu. Không giả định WAF events đầy đủ được export về Grafana trên gói Free. Không thêm công cụ chỉ để tăng danh sách.

Nguồn: https://developers.cloudflare.com/cloudflare-one/setup/secure-private-apps/private-web-app/ ; https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/ ; https://developers.cloudflare.com/waf/ ; https://developers.cloudflare.com/waf/managed-rules/ ; https://developers.cloudflare.com/turnstile/get-started/server-side-validation/ ; https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/ ; https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/ ; https://tailscale.com/docs/kubernetes-operator ; https://docs.aws.amazon.com/vpn/latest/clientvpn-admin/what-is.html ; https://developers.cloudflare.com/ssl/edge-certificates/universal-ssl/enable-universal-ssl/ .

## HPA/CA/backup vẫn là phạm vi dev cốt lõi

Người vận hành nhắc lại HPA, Cluster Autoscaler và backup/restore. Đã đối chiếu lộ trình infra G/H/I/J và chương nghiệm thu: các mục này vẫn bắt buộc theo kế hoạch, chưa hoàn tất chỉ vì có metrics nền. Cloudflare là đề xuất mở rộng sau dev cốt lõi. Đã cập nhật section 0 kế hoạch infra ngày 03/12, giữ baseline 18/11 thành lịch sử. Thứ tự observability -> blue-green/analysis/rollback -> HPA -> CA (hai ASG, 2-4 worker) -> restore/evidence/rehearsal; backup nền phải được kiểm/thiết lập trước bài gián đoạn, không chờ đến cuối. Chưa gọi live để kiểm inventory HPA/CA hoặc restore backups lần này; trạng thái dựa trên repo/hồ sơ hiện có. Không cài controller, thay autoscaling hoặc tạo tài nguyên/restore từ câu hỏi kế hoạch này.

## Workflow thủ công theo yêu cầu và bước image còn thiếu

Người vận hành cho phép chạy workflow thủ công để tiếp tục. Đã dispatch một lần trên đúng b188867, run 46935339931 kết thúc failure: Classify/Gitleaks/frontend/four JDK17 verify/Backend test gate/Trivy source success, Sonar skip theo manual feature-branch policy, image gate fail. Đã close/reopen chính PR #17 một lần (cuối cùng open, cùng head) để yêu cầu event reopened/full pull_request CI; không sửa workflow/bỏ required checks, tại lần đọc tiếp chưa có PR run mới.

Đọc trivy-images-46935339931-1 artifact15637555007: cả bốn Java image Ubuntu22.04 có 0 HIGH/CRITICAL. Frontend Alpine3.24.4 có đúng 3 HIGH cùng CVE-2026-140044: busybox/busybox-binsh/ssl_client installed1.37.0-r31, fixed1.37.0-r32. RUN apk hiện chỉ upgrade nhóm thư viện và libexpat nên chưa nâng BusyBox. Đã đọc official APKINDEX Alpinev3.24/main/x86_64, cả ba patched packages1.37.0-r32 có sẵn. Hướng dẫn người vận hành thêm ba điều kiện minimum>=r32 vào RUN apk hiện có, rồi commit Dockerfile + CHANGELOG; chưa sửa Dockerfile hoặc build ảnh thay người vận hành. Docker daemon local vẫn unavailable; không khẳng định image đã vá/scanned. Đã cập nhật PR title/body theo scope metrics+frontend dependencies và source changelog factual.

Chuẩn bị bước sau trong TEMP (không source): PodMonitor template opt-in qua monitoring.enabled, release labelmonitoring, namespaceblogapp-dev, selector app gồm gateway+3 backend, jobLabelapp, podTargetLabelsapp/rollouts hash, scrape named management port /actuator/prometheus 30s/10s. Live read SSM057cf08d-aae6-4dd8-b4bd-f61715f6b002 xác nhận Prometheus podMonitorSelector release=monitoring, namespaceSelector{}, 4 Java Pod có portmanagement, frontend chỉhttp. Helm render enable/disable/config cases pass. Server dry-run SSMf8fd3ef2-d715-410f-a729-81df6b6dad29 Success: PodMonitor serverside-applied(server dry run), không persisted. Template chưa được đưa cho người vận hành/merge; AppProject cần cho phép PodMonitor và CI cần render enabled branch khi triển khai; không bật scrape trước khi release metrics sẵn sàng. Chưa coi app metrics deployment hoàn tất.

## PR #17 đã đạt full CI ngày 03/12

Head c92a149268ff7c70c6ce57d31ab2968de17dfc97 thêm đúng ba minimum BusyBox >=1.37.0-r32, giữ UID101. Manual run46937386764 success, artifact xác nhận cả năm image có 0 HIGH/CRITICAL và ba gói BusyBox ở r32. Full pull_request run46938853397 success: frontend/four JDK17 verifies/Backend gate/Gitleaks/four Sonar/Sonar quality/Trivy source/image đều pass. Artifact full PR source-sha cfd7672b708a383d008973680163afbceb9e3c41 khớp GitHub test merge commit, parents gồm main6c087898 và đúng headc92a149; năm image đều0 HIGH/CRITICAL. Publish và GitOps PR jobs skipped đúng PR policy.

PR17 open, mergeable_state clean, mô tả đã cập nhật theo bản cuối. Changelog source đã cập nhật docs-only ở working tree, chưa commit/push. Chưa merge thay người vận hành, chưa publish/deploy hoặc bật app scrape. Bước tiếp: người vận hành merge PR17, main CI publish verified images và tạo GitOps release PR, review/deploy/preview/promote rồi thêm PodMonitor đã chuẩn bị.

## Main CI sau merge PR17: lỗi push GHCR và yêu cầu chạy lại

PR17 merged thành 4c488d24e7509560f6c143d509e41bab80a43a05. Push run46941612211 attempt1 fail tại Publish verified images, bước Recheck gates, push digests, sign and verify all five images. Frontend/four Java verify/Backend gate/four Sonar/Sonar quality/Trivy source/image/Gitleaks đều success. GHCR login thành công, gateway digest2e22e77df10b7f9df9b6b203c0f8c725a642460a69803618ef867d1b22d919e8 push/sign/verify thành công; docker push userauthservice trả EOF rồi exit1. Log chưa đủ để quy lỗi chắc chắn cho GitHub outage; chẩn đoán lỗi kết nối tạm thời trong push, không finding code/test/security.

Release manifest chỉ tạo sau đủ năm image verified; attempt1 không có completed release artifact, migration publish và GitOps PR skipped. Partial registry push không được xem là release, chưa triển khai image mới. Đối chiếu publish_images.py preflight giữ source SHA/scanned image ID và release_artifacts.py tải bằng producer artifact IDs, có test retry giữ original IDs; không phụ thuộc tên artifact theo attempt mới. Main ref vẫn đúng merge SHA, artifact attempt1 còn hạn. Đã POST rerun-failed-jobs một lần, HTTP201; đang chờ kết quả. Không sửa source/workflow hoặc nới gate.

## CI attempt2 publish thành công, job GitOps PR lỗi API compare

Run46941612211 attempt2: Publish verified images143700691589 và Publish Flyway migration images143704585151 success. Job Open dev GitOps PR143706563246 fail ở Check release still matches current main CI inputs: gh api repos/Vinh5905/blog_app_microservices/compare/4c488d24e7509560f6c143d509e41bab80a43a05...main exit1. ci_changes.py capture stderr nên log không cho HTTP status, không kết luận chắc chắn nguyên nhân dịch vụ; job chưa chạy đến App token/GitOps checkout/artifact validation/PR creation.

Gọi trực tiếp lại REST API compare đã success: identical, ahead0/behind0/files[]. Refmain vẫn đúng4c488d24. Đã kiểm tra chỉ còn một failed job, POST rerun-failed-jobs HTTP201 để chạy lại riêng Open dev GitOps PR. Không sửa source hoặc bỏ freshness gate. Chờ kết quả retry; AWS dev vẫn tắt, việc tạo PR chạy trên GitHub độc lập với cluster.

## Khôi phục CI thành công và PR release GitOps12

Run46941612211 attempt3 completed/success; Open dev GitOps PR143710239070 success. Không sửa source hoặc gate: gọi lại freshness compare đã success rồi rerun riêng failed job. Hai publish jobs của attempt2 giữ nguyên thành công.

PR https://github.com/Vinh5905/blog-gitops/pull/12 head69781a6ab63c9b1ba2281721f3a14b3bdd0751b0 chỉ đổi environments/dev/release-values.yaml. Đã tải verified-release-46941612211-2/release-manifest.json và migration-evidence-46941612211-2/migration-release.json, cả hai source_sha4c488d24e7509560f6c143d509e41bab80a43a05; đối chiếu đúng8 image refs (5app+3migration) khớp tuyệt đối với PR. Tại lần đọc gần nhất check-runs của PR head vẫn rỗng, chưa coi Helm/Checkov CI đã xanh. Chưa merge PR hoặc triển khai. Dev AWS đã tắt theo yêu cầu, không bật lại để xử lý CI.

## Bước tiếp sau bật lại: merge release PR12 rồi kiểm tra preview

PR12 vẫn open, head69781a6ab63c9b1ba2281721f3a14b3bdd0751b0, mergeable_stateclean. Helm render gate run46952071636/job143715907796 success. Digest review8images đã ghi ở trên. Hướng dẫn người vận hành merge PR12, chờ blogapp-dev auto-sync và đọc active/preview selectors của5Rollout. Chưa merge hoặc sync/promote thay người vận hành. Bước tiếp sau có preview là kiểm tra management endpointmetrics của4Java trên preview trước promote, rồi thêm PodMonitor/appProject/CIrender như chuẩn bị. Không thêm discovery trước image release. Working tree values.yaml blankline và deploy-monitoring scriptfix giữ nguyên, không sửa/stage code.

## Release metrics đã sync và paused trên dev

Người vận hành xác nhận blogapp-dev Synced/Suspended; năm Rollout Paused. Active -> preview: gateway79f7f99b4->7d89ddc997; frontend86d8cd945f->86cd5d4756; comment65cbd5dcd->69864cbf48; postd57c99577->675896d985; user54897cddd8->6b65fb64b8. Đây là chờ promote blue-green theo autoPromotionEnabledfalse, chưa coi lỗi sync.

Đối chiếu sourceproperties: bốn spring.application.name khớp tênservice, management9090 và exposureprometheus. GitOps Pod labelsapp và rollouts-pod-template-hash; portmanagement9090; các Serviceactive/preview chỉ expose8080. Hướng dẫn đọc previewSelector từ Rollout, tìm Pod đúng hash, chờReady, curl trực tiếp PodIP9090/actuator/prometheus không JWT và kiểm tra JVM metric/applicationlabel, không đi qua Service8080/publicIngress. Chưa chạy kiểm tra thay người vận hành, chưa promote hoặc thêm PodMonitor.

## Preview metrics đạt và hướng dẫn promotion

Người vận hành báo cả4Java preview PASS: Prometheus endpoint trả dữ liệu JVM và application label đúng, không JWT. Chưa coi là Prometheus đã scrape; PodMonitor chưa có. Controlplane không có kubectl-argo-rollouts (read-only SSMf8ddad27-c3f1-42f5-82c9-825e42b6e469 Success/outputrỗng). Đối chiếu source chính thức promote.go: blue-green đang pause được promote bằng clear status.pauseConditions, qua status subresource; không dùng spec.promoteFull/--full hoặc đổi autoPromotionEnabled.

Hướng dẫn kiểm HTML frontend preview rồi patch status.pauseConditionsnull cho5Rollout theo thứ tự backend->gateway->frontend, chờ activeSelector bằng previewSelector đã ghi nhận trước mỗi promote. Sau đó đọc phase/ready/active selector và Applicationhealth. scaleDownDelaySeconds300 giữ replica cũ tạm thời rồi scale0, không mặc định xóa ReplicaSet. Chưa chạy promotion thay người vận hành.

## Promotion metrics hoàn tất; code PodMonitor opt-in

Người vận hành báo năm RolloutHealthy/Ready1, active hashes đúng bản mới gateway7d89ddc997/frontend86cd5d4756/comment69864cbf48/post675896d985/user6b65fb64b8; blogapp-devSynced/Healthy. Chưa suy ra full API regression từ kiểm tra metrics.

Chuẩn bị hướng dẫn4file: projects/blogapp-dev.yml thêm namespaceResourceWhitelist monitoring.coreos.com/PodMonitor; chartvalues monitoring.enabledfalse/prometheusReleasemonitoring; devvalues monitoring.enabledtrue; templates/podmonitor.yaml chỉ sinh ở chartModeapp+enabled, namespaceblogapp-dev, releasemonitoring, selector gateway+backendServices3, jobLabelapp, app/hashpodTargetLabels, management9090/actuator/prometheus30s/10s. Không thêm Service9090 hoặc publicIngress. PodMonitor theo dõi cả active/preview Pod theo app; tránh tạo hai ServiceMonitor scrape trùng khi hai Service cùng trỏ một Pod. Steady1replica tương ứng4targetJava; blue-green có thể nhiều hơn.

Đã test đúng template trong TEMP copy chart, không sửa source: enabled app render1PodMonitor/selector4Java; defaultdisabled0; configmodeenabled0. Helm YAML render pass cả3case. CI gitops.yml hiện renderapp với environments/dev/values.yaml và release-values nên enabledevtrue được cover tự động, không cần thêmworkflow/testframework. AppProject bootstrap cần apply từ commit được review trước merge/appauto-sync. Chưa có manifest PodMonitor được persist trong cluster hoặc repo; đưa code cho người vận hành copy theo yêu cầu. Không tự stage/push.

## Review code PodMonitor người vận hành đã thêm

Đã đọc working-tree diff của chartvalues/devvalues/project và template mới: cấu hình đúng như hướng dẫn, không đổi workload image, Service hoặc publicIngress. Người vận hành đã chạy helm lint thành công, template render đúng4Java và diffcheck không lỗi; cảnh báoLF->CRLF ở devvalues là thông báo line-ending, không phải lỗi lint/render. CI hiện có dùng devvalues nên render nhánhenabled. Hướng dẫn commit/push đúng4filePodMonitor; scripts/deploy-monitoring-dev.sh fixdirty và các docs chưa theo dõi không tự stage. Saupush mở/reviewPR và bootstrap whitelistAppProject từ chính SHAđược review trướcmerge đểauto-synctạoPodMonitorđược. Chưacommit/push/applyPodMonitor.

## PR PodMonitor13 đã mở; đối chiếu live selector

Nhánh feat/blogapp-podmonitor head11fc8de0e4059f81cba5a3400f6b973fbda884b0 local/remote khớp; chỉ4filetemplate/chartvalues/devvalues/project, không stage deployscriptfix hay docs. Đã mở https://github.com/Vinh5905/blog-gitops/pull/13, CI47031214324 completed/success, required Helm render gate143996245981 success; PR mergeable_stateclean.

Read-only SSM4b23b716-18a3-4424-8d53-5649ce59e8a7 Success: Prometheus podMonitorSelector matchLabelsrelease=monitoring, namespaceSelector{}, serviceAccountmonitoring-kube-prometheus-prometheus; toàn bộ monitoringPodReady (Prom2/2,AM2/2,Grafana3/3,operator/KSM/exportersReady). AppProject whitelist hiện chưa cóPodMonitor. Reviewcoređạt; cần operatorapplyprojects/blogapp-dev.yml từ đúngSHA11fc8de trướcmerge. Không tự apply hoặc merge.

## PodMonitor đã scrape thành công

Người vận hành báo PodMonitorblogapp tồn tại. Đã kiểm chứng read-only SSM11baa2f7-1558-4ca3-8868-930a1359c2ea Success: blogapp-devSynced/Healthy; PrometheusAPIup namespaceblogapp-dev job4Java trả đúng4target, tất cảvalue1. Pod/hashes: gateway7d89ddc997-9gkfs (172.20.177.199:9090), user6b65fb64b8-hkprd (172.20.177.202:9090), post675896d985-99rrm (172.20.177.200:9090), comment69864cbf48-2gqpd (172.20.177.201:9090). Labelrollouts-pod-template-hash được chuẩn hóa thành rollouts_pod_template_hash trong Prometheus. Querycount by(application)(jvm_memory_used_bytes{namespace="blogapp-dev"}) trả cả4application, mỗiapplication8series. Đây là evidence thu thập thực tế, không chỉ render/endpointtest. Chưa có dashboardứngdụng/alert rule mới, HTTPREDvàlatency cần cótraffic; bước tiếp chuẩn bị dashboard/alert trongGit.

## Chuẩn bị dashboard BlogApp trong Git

Ảnh Explore người vận hành xác nhận cảup và heapmetric hiển thị; đã giải thíchup1bịépvềđáykhi chungtrụcbyte. Hướng tiếp: Applicationplatform-monitoring-config-dev thuộcmonitoring-dev, sourceGit platform/manifests/dev/monitoring, destmonitoring, auto/selfheal/prunefalse. Thêm Gitrepo vào sourceRepos củaAppProjectmonitoring-dev trướcmerge. ConfigMapblogapp-grafana-dashboard labelgrafana_dashboard1, dataJSONblogapp-overview.json, UIDblogapp-dev-overview, titleBlogApp/DevOverview.

Read-only SSM3653e1f5-9b8b-4e1b-994e-8dfcd0431ac5 Success xác nhận livegrafana-sc-dashboard LABELgrafana_dashboard/LABEL_VALUE1/RESOURCEconfigmap/NAMESPACE monitoring/FOLDERtmpdashboards/reloadURLlocal. Metrics process_cpu_usage có4series,HTTPcount/bucket/sum/max đã tồn tại nhưng chưa khẳng định có trafficnghiệpvụ.

Sáu panel: statUP/DOWN, tổngheapbytes mỗiapp, processCPUtrungbìnhmỗipod%, HTTPrequest/s, HTTP5xx%, latencyp95ms. HTTPloạiuri/actuator.*, 5xxfill0chỉtheoappcómẫurequest, mẫu0requestchoNaNkhônggánbừa0latency; p95cóthểNoDataởserviceidle. Dashboardbao gồmactive+previewpods; khôngcoiProcessCPU%làCPUutilization%requestscủaHPA. DatasourcevariableprometheuskhônghardcodeUID.

Đã chuẩn bị đúngYAML/JSON trongTEMP (không sửa source), HelmFiles.Get wrapper xác nhận3manifestCM/Application/projectparseđạt,JSONvalid6panel/IDunique/unitsđúng. SSM11e794da-5634-4a65-b1e0-c2a4ffef5efeSuccess: sáuPromQLvalid; availability/heap/CPU mỗiquery4series, HTTP3query0seriesvìchưacótrafficnghiệpvụsaukhilọcActuator. Hướng dẫn thêmCIstepnhẹsauInstallCheckovđểparse3YAMLvàJSONembedded, khôngthêmframeworktesthoặcnớigate. Áp dụngchartguidanceui-ux-pro-max: táchđơnvị, statuscóchữvàmàu, legendlabeled, periodrefresh30s. Chưa tạoDashboardtrongGrafana, chưaapplymergehoặcrestartstack.

## Điều chỉnh hướng dẫn dashboard: tạo UI trước rồi export

Người vận hành hỏi vì sao CMJSONdài, sau đó xác nhận chưa thực hiện các bước dashboard trong repo. Các manifest/dashboardJSON/CIstep ở phần trước chỉ là hướng dẫn, chưa có bằng chứng được thêm vào source hoặc deploy. Không yêu cầu người vận hành chép CMJSONdài nữa. Hướng đi chọn để dễ học: tạo từng panel trên Grafana, xem dữ liệu/đơn vị, saveDashboardBlogApp/DevOverview, exportClassicJSON (kiểm datasource/UID), sau đó lưu JSONriêng và dùngKustomizeconfigMapGenerator cùngApplicationmonitoringconfigđãdựkiến. Cần điều chỉnhCIvalidation theoJSON/Kustomization mới; không dùngnguyênCIstepCMJSONcũ.

Bước UI hiện tại: Dashboards/New/Newdashboard/Addvisualization/Prometheus/Code; queryup namespaceblogapp-dev endpointmanagement, Instant, legendjob; StatServiceavailability, Lastnotnull, horizontal/value+name, mapping1UPgreen/0DOWNred, saveDashboard. Chờ người vận hành tạo panel đầu tiên trước khi hướng dẫn heap/CPU/HTTP. Chưa tạo UI/dashboard thay người vận hành.

## Dashboard UI: panel availability đã tạo

Ảnh người vận hành xác nhận dashboardBlogApp/DevOverview đã lưu, panelServiceavailability hiển thị đủgateway/user/post/comment đềuUP xanh, không suy ra frontend cũng được scrape. Dashboard này tạo từUI, chưa cófileexporthoặcmanifestdashboardtrongrepo. Tiếp theo hướng dẫn panelTimeSeriesJVMheap: sumby(application)(jvm_memory_used_bytes namespaceblogapp-dev areaheap), queryRange, legendapplication, unitbytesIEC/min0, titleJVMheapusedallpods. Không chia bytes sangMiB trongPromQL vìGrafana tựformat. Đây là tổngheap cácPod mỗiapp, bao gồmblue/green khi cùng tồn tại. Ảnh tiếp theo người vận hành xác nhận panelheap đã có đủ4series/legendservice, trụcbytesIEC hiển thịMiB; dạngrăngcưacóthểphảnánhGC, khôngkếtluậnmemoryleakchỉtừảnh.

Bước UI tiếp theo là panelProcessCPUaverageperpod, query100*avgby(application)(process_cpu_usage{namespace="blogapp-dev"}), Range/legendapplication, TimeSeries, Percent0-100/min0/max100/decimals2. Đây là processCPU metric, không tương đương CPUutilization so với requests dùng bởiHPA. Ảnh người vận hành xác nhận panelCPU có4series với unitpercent0-100. TrụcMax100 làm dao động nhỏ khó quan sát; hướng dẫn có thể bỏMax đểautoscale, giữMin0. Không kết luận CPUchínhxác0 chỉtừảnh.

Bước tiếp UI: HTTPrequest rate=sumby(application)(rate(http_server_requests_seconds_count{namespace="blogapp-dev",uri!~"/actuator.*"}[$__rate_interval])), Range, legendapplication, TimeSeries, requests/sec/min0/decimals2. LoạiActuator đểkhôngđếmprobes/scrape. QueryđãvalidtrênPrometheusởbướcchuẩnbị, nhưnglúcđó0seriesvìchưacótrafficnghiệpvụ. Hướng dẫn đăng nhập/xem bài viết quawebđểphátsinhrequest rồiđợi1-2phút; khôngbơm401lỗigiảđểlấydữliệu. Ảnh người vận hành xác nhận panelHTTPrequest rate đã có dữ liệu và unitreq/s, legendbốnservice; không suy ra traffic tải cao từ dữ liệu nhỏ.

Bước UI tiếp: HTTP5xxerrorrate, dùngqueryđãkiểmtra ởchuẩnbịdashboard: 100*(sumbyapplication(ratecountstatus5xx) or 0*sumbyapplication(ratecountall))/sumbyapplication(ratecountall), cùngnamespaceblogapp-dev/loạiuriActuator/windowrateinterval. Fallback0theoapplicationchỉđểhiện0khicórequestnhưngchưacóseries5xx; appkhôngrequest0/0choNaN/NoData, khôngfakehealthy. Range/TimeSeries/Legendapplication/Percent0-100/min0/max100/decimals2. Không tạo5xxgiảtrênwebđểfillpanel. Ảnh người vận hành xác nhận đã thêm panel5xx, Range/legendapplication/min0/max100/decimals2 và dữ liệu đang có đường0. Unit vẫnChoose trong ảnh nên chưa hoàn tất định dạng%; hướng dẫn chọnPercent0-100 rồiSave. Ảnh chỉ hiện cuối query, không suy ra đã kiểm toàn bộ query từảnh.

Bước cuối UI: HTTP latency p95 query1000*histogram_quantile(0.95,sumby(le,application)(rate(http_server_requests_seconds_bucket{namespace="blogapp-dev",uri!~"/actuator.*"}[$__rate_interval]))), Range/legendapplication/TimeSeries/ms/min0/maxauto/decimals1. Queryđãkiểmtravalidởchuẩnbịdashboard. p95ước lượngtừbucket/cửasổrate; serviceidle/ítmẫu cóthểNoDatahoặcdaođộng, không tựsuyraendpointdown. Chờ ảnh/ngườivận hành lưu paneltrước bước exportClassicJSON. Chưaexporthoặcthêmcode dashboard vào repo.

## Panel p95 đã hiển thị; chuyển sang export JSON

Ảnh người vận hành trongEditpanelHTTP latencyp95 xác nhận queryhistogram_quantile0.95/sumby(le,application)/ratebucket/nhân1000 và đơn vịms. Gateway/comment có điểm trong khoảngtraffic; không suy ra servicekháclỗi từserieskhôngcóđiểm. Chưa coi đãSavechỉtừảnhEdit.

Hướng dẫnSavepanel/Back/SaveDashboard, Exportascode/AdvancedModelClassicJSON, SharewithanotherinstanceOFF đểkhôngtạoimportplaceholder. Lưu fileexportthực tế thành platform/manifests/dev/monitoring/blogapp-overview.json trong repoGitOps; chưacommit/pushkhi chưa cóKustomization vàCIvalidationmới. Saukhiuserbáođãlưu,mìnhđọcfileUID/datasource/query/unitđểđưaKustomizegeneratorvàApplication/project/CIcodephùhợp. KhôngtựghiđèJSONhoặctạofileDashboardthayuser.

## Export JSON thực tế đã lưu và được review

Người vận hành lưu platform/manifests/dev/monitoring/blogapp-overview.json,16322bytes. Đã đọc đủ6panelStat/TimeSeries,2hàngmỗihàng3panel,UIDadvfcrz/titleBlogAppDevOverview/schema42/version8, datasourceuidprometheus cảpanel/targets, không__inputs/placeholder. Truy vấnkhớphướngdẫn; heapbytes,CPUpercent/maxauto,requestreqps,5xxpercent/min0/max100,p95ms. Unit5xx đãsửađúngtrongexport. Refresh đangrỗng, hướngdẫnsửa30s. Không đổiUID đểcậpnhật dashboardđangcó, không tạoUIDmới.

Repo lúc kiểmtra vẫnfeat/blogapp-podmonitor, dirtydeployscriptfix/untrackeddocs/dashboardJSON; chưa cóApplicationdashboard/Kustomization/sourceRepoGit trongmonitoringproject, chưađổiCI. Chuẩn bịcode: KustomizeconfigMapGenerator từJSON, namespace monitoring/labelgrafana_dashboard1/disableNameSuffixHashtrue; Applicationplatform-monitoring-config-dev cùngmonitoring-dev; thêmGitRepo và2stepCIrender/validateJSONcontentfidelity. LocalWindowskubectl cósẵnDockerresourcesbin, không cầndaemon đểrender. Test trongTEMP bằngkubectlkustomize sinhđúng1ConfigMaptênổnđịnh/namespace/label,JSONembeddedkhớpfileexportnguyênvẹn,6panel/UIDadvfcrz. Không sửa source/fileexport bằngtool. User sẽ thêmcode vàchạykiểmtra trướccommit/push.

## Validator dashboard chuyển thành script riêng

Người vận hành yêu cầu không nhúng khốiPython dài trongCI. InlinePython vẫn hợp lệ nhưng chuyểnlogic vào ci/validate-dashboard.py, workflowgọiscriptvớihaiđườngdẫn sourceJSON/renderedYAML saubướcInstallCheckov. GiữPyYAMLdependencyđangcóquaCheckov nhưci/rollout-pods.py. ScriptparseJSON/YAML, yêu cầuđúng1ConfigMapchứakeyblogapp-overview.json, so sánhnộidungembeddedvớifileexport; failexitnonzero nếu thiếu/trùng/sai. Không thêmframeworktesthoặccài dependency mới. ĐãkiểmASTcủacodeđềxuất, chưa ghi script vào source; user sẽcopy/thêm. Liveworkflow đãcóRender monitoring configuration, chưa cóValidateinline/script ởlầnđọcnày.

## PR dashboard14 review và CI đạt

Đã đối chiếu local/remoteheadd17c8bc0bc39bd05b0f89e034db49bf8de3ac063, đúng7filedashboard/project/Application/Kustomize/validator/workflow/runbook; deploy-monitoringscriptfixkhôngtrongcommit. Mở https://github.com/Vinh5905/blog-gitops/pull/14. CI47040896415/job144028664731 completed/success, Helmrendergate success, PRmergeable_stateclean. RenderKustomize đã qua trênrunner, validatorvàCheckovđạt. Không cófindingscần sửa trongscopeđãreview.

Bước tiếpoperatorapplyprojects/monitoring-dev.yml từđúngSHAđược review, rồimergePR14; rootauto nhậnApplicationplatform-monitoring-config-dev, childautosynctạoConfigMapblogapp-grafana-dashboard namespace monitoring. ChưaapplyProject/merge/deploythayoperator. CầnkiểmArgoSyncedHealthy,ConfigMap/sidecarfilevàGrafanaprovisioningUIDadvfcrz đểchứngminhdashboardđượcnạptừGit, khôngchỉthấybảnUIđãtạotrước.

## Application dashboard NotFound: PR14 chưa merge

Người vận hành applyAppProjectmonitoring-dev thànhcông, rootSyncedHealthy nhưng childApplication/ConfigMapNotFound. Đã kiểm GitHub: PR14 vẫnopen/mergedfalse, mainde0f22dac0dfc4df345d54baa9fb7230e85d16d405 chưa cóplatform-monitoring-config-dev.yml (contentsAPI404). Vì vậy chưa códesiredApplicationtrênmain; rootSyncedHealthykhôngmâuthuẫn. HướngdẫnmergePR14 rồichờrootautosync vàkiểmchild/ConfigMaplại. Không patchoperation/root hoặc applyApplicationtrực tiếp từfeaturebranch đểvượtquytrìnhGit.

## Dashboard GitOps provisioning đã nghiệm thu

Người vận hành báo platform-root-dev/platform-monitoring-config-dev SyncedHealthy vàConfigMapblogapp-grafana-dashboard tồn tại. SSM1a875803-045d-4c79-8a20-febc264e4b05 Success: ConfigMaptrackingplatform-monitoring-config-dev:/ConfigMap:monitoring/blogapp-grafana-dashboard; UIDadvfcrz/6panels. SHA256aaa85cbc31e60860ba588b45c6c214d795d5305e6d8990b7001686a63290b6bd khớpGitblobcommitd17c8bc,ConfigMapdata và/tmp/dashboards/blogapp-overview.json. SidecarlogWritingfile/reloadHTTP200Dashboardsconfigreloaded, Grafana provisioning.dashboardfinishedtoprovisiondashboards. ĐủevidenceGit->ArgoCM->sidecar->Grafanaprovisioning, khôngchỉdashboardUIcũ. ChưarestoretestdisasterhoặcrestartGrafanađểthử; khôngcầnrestartđểmốcprovisioningnày. Cậpnhậtrunbooktrackedtrongworkingtree, chưacommit/pushdocs.


## Resume dev và bước alerting ngày 03/12/2026

Đã bật lại RDS, hai EC2 cố định và hai ASG (mỗi AZ min1/desired1/max2). Worker mới 1a i-0f091adfa4a71f17b và 1b i-046dee9709c860d06; node Ready, CSR tự Approved/Issued. Ba PVC cũ Bound và volume attach lại worker AZ1a. SSM 235160b6-2a4a-4424-88fe-cc0af0a7d967 xác nhận monitoring Ready đầy đủ, bốn Java scrape target up=1 và dashboard ConfigMap tồn tại. SSM dc3d3557-a0fc-4892-ac8c-4cc64f3eba8f xác nhận blogapp-dev/platform-monitoring-dev/platform-monitoring-config-dev Synced/Healthy.

Prometheus ruleSelector thực tế là matchLabels release=monitoring; ruleNamespaceSelector là {}. Hướng dẫn kế tiếp thêm PrometheusRule trong platform/manifests/dev/monitoring và tham chiếu qua resources của Kustomize. Chưa tạo hoặc triển khai rule trong phiên bật máy này; chỉ hướng dẫn code để người vận hành copy. Cảnh báo mất metrics cần phân biệt target còn tồn tại nhưng scrape thất bại và target biến mất. Các Pod active/preview đều được PodMonitor chọn; metrics availability không thay thế kiểm tra HTTP website từ bên ngoài. Sau đó bổ sung HTTP5xx/p95 và xác minh firing/resolved với Alertmanager.


### Kiểm tra rule mất metrics ngày 03/12/2026

Người vận hành đã thêm platform/manifests/dev/monitoring/blogapp-alerts.yaml và resources tương ứng trong kustomization.yaml trên nhánh feat/blogapp-alerts. Local Kustomize render có đúng ConfigMap dashboard và PrometheusRule blogapp-alerts, namespace monitoring, release=monitoring. ci/validate-dashboard.py xác nhận dashboard JSON và ConfigMap vẫn khớp; git diff --check không có lỗi whitespace.

SSM a2dcd474-33ea-4314-a09e-115a3889029c Success: promtool check rules /dev/stdin xác nhận SUCCESS: 1 rules found; kubectl apply --dry-run=server chấp nhận PrometheusRule. Không tạo rule thật trên cluster, không tự sửa source. Bước kế tiếp người vận hành commit/push riêng hai file cấu hình, sau đó review PR và merge để Argo auto-sync.


### PR cảnh báo metrics

PR #15 https://github.com/Vinh5905/blog-gitops/pull/15 đã mở từ feat/blogapp-alerts, commit e7bd1cbca074f9c98fc95f7048380f0ac50179f4. Diff chỉ gồm blogapp-alerts.yaml và kustomization.yaml; nhánh không chậm hơn main ở thời điểm review. Review không có lỗi chặn merge, scope là metrics availability tổng hợp active/preview. GitOps CI run 47058744126, job Helm render gate 144088598301 completed/success; PR mergeable=true, mergeable_state=clean. Chưa merge hoặc triển khai rule thật; người vận hành merge rồi kiểm tra Argo sync và Prometheus nạp rule.


### Nghiệm thu triển khai rule sau merge PR #15

PR #15 merged commit 52dbbed72b9e9d195439c01aff5e1d813b011b67 ngày 03/12/2026. SSM c543959a-0915-4599-950a-0b871207d0d8 Success xác nhận platform-monitoring-config-dev Synced/Healthy đúng revision này, reconciledAt 2026-12-03T07:35:53Z. PrometheusRule monitoring/blogapp-alerts có release=monitoring và tracking-id thuộc platform-monitoring-config-dev.

Prometheus /api/v1/rules xác nhận BlogAppMetricsUnavailable đã nạp, duration=120, health=ok, state=inactive, lastError=null, activeAlerts=0; cả bốn Java service đều up=1. Đây là trạng thái bình thường khi metrics khỏe, không phải rule bị tắt. Không patch/sync tài nguyên thủ công hoặc tạo sự cố để kích hoạt alert trong lần kiểm tra này. Chưa nghiệm thu firing/resolved hoặc notification receiver. Các bước tiếp: HTTP5xx, p95, rồi xác minh hành vi alert và cấu hình kênh nhận thông báo.


### Kiểm tra hai cảnh báo HTTP ngày 03/12/2026

Người vận hành đã thêm nhóm blogapp.http vào blogapp-alerts.yaml trên nhánh feat/blogapp-http-alerts. BlogAppHighHttp5xxRate dùng tỷ lệ 5xx >5% trong cửa sổ 5 phút, số request ước tính >=20/5 phút, for2m. BlogAppHighHttpLatency dùng histogram p95 >1 giây trong cửa sổ 5 phút, cùng traffic guard, for5m. Hai rule nhóm theo namespace/application và bỏ uri /actuator.*; tổng hợp active/preview. Ngưỡng ban đầu cho dev, chưa phải SLO đã được nghiệm thu bằng tải thực tế.

Review xác nhận rule availability cũ không đổi; YAML có đúng hai nhóm và ba rule. Kustomize render thành công, validator dashboard vẫn khớp. SSM 66171d53-2c00-4c8e-a7c6-17b516f42186 Success: promtool SUCCESS: 3 rules found; server dry-run chấp nhận cấu hình cập nhật. Chưa sửa PrometheusRule thật, chưa kiểm tra firing/resolved của rule mới. Bước kế tiếp commit/push riêng blogapp-alerts.yaml rồi review PR/CI.


### PR hai cảnh báo HTTP

PR #16 https://github.com/Vinh5905/blog-gitops/pull/16 đã mở từ feat/blogapp-http-alerts, commit 704e4446cdee08327501e5377bcdce910c7572c3. Remote diff chỉ thay đổi blogapp-alerts.yaml, giữ nguyên rule availability, bổ sung nhóm blogapp.http. Review không có lỗi chặn merge; hai ngưỡng và traffic guard đúng phạm vi dev đã thống nhất, tổng hợp active/preview.

GitOps CI run 47060856705, job Helm render gate 144095685646 completed/success. PR mergeable=true, mergeable_state=clean. Chưa merge hoặc triển khai hai rule mới; sau merge xác minh Argo revision, Prometheus loaded rules và health trước khi kiểm tra firing/resolved/notification.


### Nghiệm thu triển khai ba rule sau PR #16

PR #16 merged commit 08b5563121a198e080f30abce034d3f5b316a06f ngày 03/12/2026. SSM e4a6fac8-9217-4eeb-9056-3ccf853260fd Success xác nhận platform-monitoring-config-dev Synced/Healthy đúng revision này, reconciledAt 2026-12-03T07:48:59Z. Resource blogapp-alerts do Application này quản lý chứa ba rule; Prometheus /api/v1/rules đã nạp đủ BlogAppMetricsUnavailable/BlogAppHighHttp5xxRate/BlogAppHighHttpLatency, health=ok, lastError=null, state=inactive, activeAlerts=0, duration lần lượt120/120/300 giây. Cả bốn target Java up=1.

Đã xác minh triển khai và đánh giá không có lỗi; chưa tạo traffic lỗi/chậm hoặc nghiệm thu firing/resolved và gửi thông báo. Không sync/patch thủ công hoặc sửa live rule trong lần kiểm tra. Tiếp theo chọn kênh nhận thông báo, cấu hình Alertmanager qua GitOps với credential trong Secret, rồi kiểm tra firing/resolved và delivery có kiểm soát.


### Chuẩn bị Slack receiver

Người vận hành chọn Slack để nhận alert. Hướng dẫn tạo channel blogapp-dev-alerts, Slack App BlogApp Alertmanager, bật Incoming Webhooks và tạo webhook gắn đúng channel. Không thu thập webhook URL trong chat hoặc commit plaintext vào Git.

Đã kiểm tra chart kube-prometheus-stack 94.2.2: alertmanager.tplConfig=false giữ nguyên template Alertmanager; template secret.yaml chỉ chạy Helm tpl khi cờ này bật. alertmanager.alertmanagerSpec.secrets mount Secret vào /etc/alertmanager/secrets/. Thiết kế tiếp theo: Secret monitoring-slack-webhook key webhook-url được bootstrap tương tác trên control plane; receiver slack-dev dùng api_url_file=/etc/alertmanager/secrets/monitoring-slack-webhook/webhook-url, send_resolved=true, route giới hạn namespace=blogapp-dev/environment=dev, giữ receiver null cho các alert ngoài phạm vi. Config không chứa URL, quản lý trong Application platform-monitoring-dev, stack vẫn manual sync trong giai đoạn hoàn thiện.

Chưa tạo Slack App, webhook, Secret hoặc sửa cấu hình Alertmanager trong bước chuẩn bị này. Nguồn: Slack Incoming Webhooks docs; Prometheus Alertmanager slack_config; template/values chính thức của chart đã pin.


### PR Slack Alertmanager và bootstrap credential

PR #17 https://github.com/Vinh5905/blog-gitops/pull/17 đã mở từ feat/alertmanager-slack, head 86d656979a2601a119afd284870ea81302e81dbf. Review remote diff đúng ba file: Application monitoring, script bootstrap Slack Secret và docs/slack-alerts.md; không bao gồm dirty deploy-monitoring-dev.sh hoặc các docs cũ. GitOps CI run 47065389691, job Helm render gate 144110949443 completed/success; mergeable=true, mergeable_state=clean.

Hướng dẫn người vận hành dùng SSM trên control plane i-0d771914a601b65ce, tải bootstrap-slack-secret.py từ commit đã review 86d656979a2601a119afd284870ea81302e81dbf và chạy python3 trực tiếp để getpass có TTY. Webhook được nhập riêng, không cung cấp trong chat. Sau khi Secret monitoring/monitoring-slack-webhook tồn tại mới sync platform-monitoring-dev; chưa xác nhận Secret đã tạo hoặc Slack đã nhận thông báo trong bước mở PR này.


### Triển khai Slack receiver sau merge PR #17

PR #17 merged commit 8e3473819c9719bb98f4a129371eeff4cc5441d3. Preflight SSM 7907b17c-a7d8-4cd8-94be-15405a89d715 Success: root Synced/Healthy đúng revision, spec child có slack-dev và Secret reference; monitoring-slack-webhook tồn tại và key webhook-url không rỗng. Không in hoặc thu thập URL.

Sync manual dùng revision chart94.2.2, ServerSideApply=true/RespectIgnoreDifferences=true và marker riêng. Trong lần đầu worker1a i-0f091adfa4a71f17b mất Kubernetes heartbeat/SSM command delivery, node NotReady dù EC2 system/instance checks OK. Control plane và worker1b vẫn Ready. Reboot riêng worker1a để khôi phục, không terminate instance, force-detach/xóa EBS hoặc sửa source. Node về Ready; nguyên nhân gốc mất heartbeat chưa được xác định. Lần sync đầu thất bại vì admission-create Job biến mất khi controller mất kết nối. Lần retry áp dụng được config nhưng operation thất bại lúc init-config-reloader còn khởi tạo; sau khi Pod Ready, sync idempotent cuối hoàn tất.

SSM eea1e1cc-baaf-4692-9c64-32a0e0941e56 Success: file Secret mount có dữ liệu, amtool chấp nhận live config với4inhibit rules/2receivers/1template, API status chứa slack-dev/api_url_file/send_resolved, config reload successful=1. Ba PVC monitoring Bound đúng volume cũ; năm Rollout BlogApp Healthy/Ready1.

SSM fdf12a76-5aaa-4cb3-89ee-652e0167abb3 Success, marker slack-20261203T084026Z-41470: platform-monitoring-dev Synced/Healthy/Succeeded, Alertmanager2/2Ready. SSM ea94cf3e-0adc-46e9-81eb-282a418fef55 Success: ba nodeReady, ba rule healthok/inactive, bốn targetup1. Baseline Slack notifications_total=0, mọi failed counter=0; chưa nghiệm thu gửi/nhận notification thật. Bước tiếp theo controlled firing/resolved và xác nhận trong channelSlack. Waiter cũ59199e9c-ef8b-4375-9bb0-427fef4778dd và diagnostic pending5bae1a7f-2da1-4c58-b72e-c31f76d6a27d đã yêu cầu cancel; không để chúng yêu cầu sync khác.


### Tắt dev sau triển khai Slack ngày 03/12

Đã xác minh tắt xong lúc 15:57:23 03/12/2026 giờ Việt Nam: control plane/automation stopped, hai ASG min0/desired0/max2 rỗng, hai worker đã thu hồi, RDS stopped. Ba PVC monitoring Bound trước tắt và cả ba EBS available/unattached ở snapshot cuối. Không xóa Secret Grafana/Slack hoặc dữ liệu. RDS tự restart theo AWS lúc 15:56:22 10/12/2026 giờ Việt Nam.

Preflight aaea4831-b762-42ed-8c38-2409541839cc, drain a7cc778b-6b57-44e9-950f-1f61b4d4a71b và finishCSI b6c62d05-84b0-46b2-b63b-417317910290 đều Success. Chờ ASG rỗng rồi mới tắt control plane. Snapshot TEMP/blogapp-dev-shutdown-slack-final-20261203.json completed=true. Khi resume giữ các credential và nghiệm thu tiếp Slack firing/resolved; baseline trước tắt notifications_total=0, không tuyên bố đã kiểm chứng delivery.


### Resume dev để nghiệm thu Slack lúc 22:22 03/12/2026

RDS available, fixed EC2 running/checksOK; hai ASG min1/desired1/max2 với worker1a i-00dadc81290d5b080/IP10.10.10.18 và worker1b i-085c9f434956a9431/IP10.10.11.163, đều InService/Ready. Bootstrap hai Automation Success; bốn CSR mới autoissued. Health SSM4282dc6b-8f9f-46aa-b45a-7e0a0c38a378 Success: Pod Argo/monitoring Ready, ba PVCBound/VAattachedtrue trên1a, năm RolloutHealthy, bốn targetup1, Slack Secret mount và receiver/reloadOK, counterSlack0. SSMb5d01d2d-374f-474b-b231-8530fc91113f Success: ba ruleinactive/healthok sau startup.

Đã chuẩn bị code script tương tác để người vận hành copy vào repo và kiểm notification Alertmanager -> Slack bằng alertsynthetic có nhãn test. Script cần giữ cùng labelset khi resolve, có endsAt hữu hạn để không để alert vô hạn; job label riêng mỗi lần để group_wait30s áp dụng cho nhóm mới. Người vận hành quan sátFIRING rồi Enter gửiRESOLVED, thông báo resolved có thể chờ group_interval5m. Chưa tạo file script trong source hoặc gửi tin bằng tool. Bài này không thay nghiệm thu logic ba rule/nguồnmetrics; không gây lỗi app hoặc sửa live rule.


### Slack FIRING/RESOLVED đã nghiệm thu tạm

User cho phép chạy tạm, không push script test. Run slack-temp-20261203153007-3de2c1: POSTFIRING 22:30:17 03/12/2026, POSTRESOLVED 22:33:32 03/12/2026, xác minh cuối 22:38:47 03/12/2026 giờVN. User xác nhận thấy đủhai tin trong #blogapp-dev-alerts. Counterattempts/completed0->2, failed0; active test0. Tempstatefile đã xóa, ba nodeReady/năm RolloutHealthy. SSMfinal199c2226-e6d7-40b7-9d01-3eabb0489cbe Success. Không đọc webhook, sửa rule/config hoặc tạo lỗi app. docs/slack-alerts.md lưu phương pháp và bằng chứng; không commit/push script. Chỉ nghiệm thu Alertmanager->Slack, chưa thay bài đo logic ba rule. Tiếp theo Alloy/Loki logging.

## Nghiệm thu Alloy OTLP và Tempo ngày 11/12/2026

- GitOps PR #23 đã merge tại 9231019aa971bd161e9287629853513ca63f2d63. Alloy chart 1.16.0/app v1.22.0 thêm receiver OTLP HTTP 4318 và gRPC 4317, memory limiter, batch, queue/retry rồi gửi tới Tempo gRPC 4317. Service vẫn ClusterIP, pipeline log giữ nguyên.
- Trong lúc sync gặp lại sự cố worker1a/Argo CD; xem [hồ sơ worker và repo-server](troubleshooting/12-worker-notready-reposerver-restart.md). Sau phục hồi, operation Alloy đang chờ đã tự tiếp tục và đạt Synced/Healthy/Succeeded; không cần tạo operation chồng lên.
- Người vận hành xác nhận Service monitoring-alloy có 12345/4317/4318 và DaemonSet desired/current/ready/updated/available=3. Ba Pod mới 2/2 Running, không restart tại thời điểm kiểm tra.
- Infra PR #13 merge tại 73b618e5d91df30809f65449cdabdee2d3da7746; người vận hành áp dụng bằng playbook 50-argocd.yml. Bảy Pod Argo CD mới Ready, không restart sau khoảng năm phút. Requests/limits và topology spread mềm đã được kiểm tra bằng Helm render trước PR; chưa có output đối chiếu đầy đủ resources của live Pod trong hội thoại.
- Worker1a sau phục hồi: uptime 33 phút, load 0.21/0.34/0.39, available RAM 1.5GiB. Bốn mẫu vmstat sau dòng đầu đều b=0/wa=0; PSI memory avg10/60/300=0, PSI I/O gần 0. Người vận hành uncordon và xác nhận cả ba node Ready.

### Trace thử đã tới Tempo

Người vận hành chạy Python chuẩn trên control plane: lấy ClusterIP monitoring-alloy qua kubectl, tạo một span OTLP/JSON và POST /v1/traces qua cổng 4318. Trace dùng service.name=blogapp-trace-smoke, deployment.environment.name=dev, scope manual-smoke-test và tên span alloy-to-tempo-smoke. HTTP 200 và không có rejectedSpans trong phản hồi đã được script kiểm tra.

Trace ID: 33c507892bf65b698c49ef70bbd43069.

Bài đọc lại lấy ClusterIP Service tempo và GET /api/traces/<traceID> trên cổng 3200, Accept: application/json. Script retry hữu hạn khi 404, parse JSON và kiểm tra có đúng tên service/span; người vận hành gửi kết quả PASS. Đây là bằng chứng một trace tổng hợp đi qua Alloy rồi truy vấn được tại Tempo, không chỉ receiver trả HTTP 200.

Ảnh người vận hành xác nhận Grafana Explore -> Tempo -> Trace ID hiển thị đúng trace 33c507892bf65b698c49ef70bbd43069, service blogapp-trace-smoke, span alloy-to-tempo-smoke, Services=1, Spans=1 và Duration=1ms. Thời lượng 1ms do script đặt endTimeUnixNano trừ startTimeUnixNano, không phải phép đo độ trễ mạng, collector hay request BlogApp. Đã nghiệm thu đường trace tổng hợp -> Alloy -> Tempo -> datasource Grafana.

Trong bước mở UI, credential từ Secret bị từ chối; người vận hành chạy CLI reset-admin-password --password-from-stdin, lấy password từ Secret hiện có và trỏ đúng config/data path của Pod. Script báo Success. Log tiếp theo xác nhận user đang bị tạm khóa do nhiều lần đăng nhập sai; hướng dẫn dừng thử, chờ hết cửa sổ khóa mặc định và dùng lại credential. Ảnh Explore sau đó chứng minh người vận hành đã truy cập được Grafana. Không thu thập giá trị mật khẩu, không thay Secret hoặc tắt brute-force protection. Cần giữ phân biệt reset password thành công với hết khóa đăng nhập.

Chưa nghiệm thu trace do ứng dụng Java tạo, propagation gateway/backend/JDBC, log correlation, độ bền sau restart hoặc restore. Bước tiếp theo: Java Agent qua source CI/GitOps. Trace thử tuân theo [OTLP JSON](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding) và [Tempo trace-by-ID API](https://grafana.com/docs/tempo/latest/api_docs/).

### Release Java Agent và lỗi truststore sau restart

Source PR #18 đóng gói Java Agent 2.34.0 và vá glibc cho bốn image ứng dụng. Main release đầu tiên bị chặn tại scan image migration do migrations/Dockerfile còn glibc cũ; source PR #19 bổ sung bản vá cho stage Flyway dùng chung. Main CI run 48719974760 thành công. GitOps PR #24 merge tại d41dd970f981e7a910c2b00e3c492b9b1f3f08ec; đủ năm digest ứng dụng và ba digest migration khớp artifact của source 8594d626cb42aca56ea7d5a6f04e528e0fa86bdf. Agent mới được đóng gói, chưa bật tại runtime.

Kiểm tra cluster tiếp theo: postservice migration Complete, hai migration userauth/comment hết activeDeadlineSeconds=600 trong lúc Events mới ghi nhận Pulling image. Ba backend cũ không Ready; log init rds-truststore của userauth xác nhận alias rds-ca-1 already exists. Ba node đều Ready, RAM khoảng 59-68% và CPU 7-8% trong mẫu đo; dữ liệu này không chứng minh nguyên nhân kéo image chậm.

Nhánh fix/rds-truststore-restart thêm bước dọn truststore.p12 và rds-ca-*.pem trong thư mục emptyDir trước khi import, áp dụng cho template backend và migration. Kiểm chứng bằng CA RDS thật: script cũ lỗi khi chạy lần hai; bản sửa chạy lại thành công và chứa đủ ba certificate trên cả UID 999 của app và UID 10001 của migration. Helm render đã kiểm bước dọn trước import ở đủ ba Rollout backend và ba Job migration. Bản sửa chưa được nghiệm thu trên cluster; cần merge/deploy, xử lý việc kéo image và retry migration, kiểm tra preview rồi promote trước khi bật Agent.

### Khôi phục và promote release ngày 11/12/2026

GitOps PR #25 merge tại 4b195589e580f116a0979f48c9657eb7475f897d; CI run 48730793421 passed Helm render, dashboard validation và Checkov. Sau auto-sync, cả ba Job migration Complete trong 9-12 giây, operation Succeeded. Init của postservice mới có đúng dòng dọn truststore và log ba lần Certificate was added to keystore. Đây là bằng chứng triển khai thành công; chưa thực hiện thử restart lặp trực tiếp trên cluster để thay bài kiểm Docker.

Worker1a kéo postservice thành công sau 12 phút 22 giây. Hai mẫu content active tăng 51.38MB lên 54.53MB; disk còn 6.5GB. UserAuth chờ image vượt progress deadline; worker1b được xác nhận có đúng digest UserAuth trong cache. Sau hướng dẫn khôi phục preview, người vận hành xác nhận cả năm Rollout Paused/BlueGreenPause. Chưa xác định nguyên nhân gốc khiến tải GHCR chậm; log RemoveContainer already in removing state chưa chứng minh quan hệ nhân quả với tốc độ tải.

Kiểm preview xác nhận Service selector khớp revision, Pod Ready, frontend HTTP thành công và Agent JAR đọc được trong bốn image Java. Smoke trực tiếp backend preview passed signup/login, posts/comments, JWT sai 401 và ownership sai 403; sau promote ba backend, smoke qua gateway preview cũng passed cùng các API. Script tạo tài khoản tổng hợp và dọn bài/bình luận khi thành công; tài khoản test vẫn còn. Bài gateway preview dùng frontend preview riêng, không được coi là kiểm tra HTTPS/browser cùng origin.

Sau promote gateway/frontend, người vận hành xác nhận năm Rollout Healthy/Ready=1: gateway 6888b6c464, frontend 769985674d, comment 576f8f89bf, post 845495db76, userauth f596fb9f7. Application blogapp-dev Synced/Healthy. Chờ smoke qua tên miền HTTPS và bật Agent trong Pod runtime; chưa có trace ứng dụng thực, chưa nghiệm thu lại blue/green với tracing bật.

Cập nhật nghiệm thu: người vận hành xác nhận smoke HTTPS trên https://dev.blogapp.todicode.tech PASS bằng script của source 8594d626cb42aca56ea7d5a6f04e528e0fa86bdf. Release đang active đã qua kiểm HTTP/API qua domain; kết quả này không thay bài kiểm browser tương tác hay trace ứng dụng.

Chuẩn bị runtime tracing: đã kiểm bản đề xuất trong chart tạm, chưa sửa code trong working tree. Helper env chỉ render trên bốn container app Java; không xuất hiện trong init containers, migration Jobs, frontend hoặc chartMode=config. App/config lint và render với CI fixture đều PASS; tracing.enabled=false tạo đúng manifest app của baseline, enabled thiếu endpoint bị từ chối. Cấu hình dev đề xuất OTLP http/protobuf qua Alloy 4318, parentbased_traceidratio=1.0 trong lúc nghiệm thu, metrics/logs exporters=none. Còn chờ người vận hành thêm code, review/push, CI và triển khai preview.

Người vận hành đã thêm đủ năm file runtime tracing trên feat/java-agent-tracing. Rà trực tiếp working tree xác nhận helper đúng service.name cho bốn app; Agent chỉ ở container app, không ở init/migration/frontend. Render app/config và chế độ tracing disabled đều đạt; người vận hành báo cả hai mode Helm lint/render PASS. Còn một dòng trống dư cuối charts/blogapp/values.yaml cần dọn trước commit; chuẩn hóa newline cuối environments/dev/values.yaml cùng bước đó. Chưa push/review CI hoặc triển khai preview tracing.

### Trace HTTP/JDBC thực từ Post preview

PR #26 merge tại 7ee1fd155f3d0878df41f347d1df1e51c1c95173; CI run 48740045498 PASS. Người vận hành xác nhận Application Synced/Suspended/Succeeded, bốn Java preview Paused/Ready/không restart; frontend Healthy. Preview hashes: gateway 8f45fd575, userauth 557cdf8595, post 86894b5d7c, comment 5dbd5bc87f. Log bốn preview đều có JAVA_TOOL_OPTIONS và Agent 2.34.0. Mẫu memory active/preview: gateway 178/259Mi, userauth 268/338Mi, post 281/359Mi, comment 279/344Mi. Đây là snapshot khác tuổi/workload, chưa phải phép đo riêng overhead Agent.

Script tạo một tài khoản test qua UserAuth preview, đăng nhập và GET /api/post/getAllPosts qua Post preview với traceparent sampled. JWT/password không được in; tài khoản test còn trong database. Ảnh Grafana xác nhận trace d784fd0a3ee646788f7a6670df39f5cc, service postservice, HTTP GET 200, duration 1.19s, Services=1, Spans=4. Các span lồng nhau: HTTP 1.19s → PostRepository.findAllByOrderByCreatedAtDesc khoảng 1s → SELECT com.pnimac.post.model.Post 263.98ms → SELECT postdb.post 6.06ms.

Đã có bằng chứng Java Agent → Alloy → Tempo → Grafana cho HTTP và JDBC của request ứng dụng thật. Thời gian span cha bao gồm span con nên không cộng bốn duration. JDBC 6.06ms là khoảng thời gian quan sát từ phía ứng dụng, gồm driver/network/database; không đại diện riêng CPU SQL server. Phần thời gian ngoài JDBC cần thêm trace và dữ liệu JVM/pool để quy nguyên nhân; chưa kết luận cold start, GC, ORM hay database gây chậm. Trace hiện đi thẳng Post preview, chưa chứng minh propagation Gateway → Post/JDBC. Bốn Java Rollout chưa được promote tại mốc này.

### Propagation Gateway → Post → JDBC đã có bằng chứng

Sau khi smoke CRUD/JWT/ownership trên ba backend preview có Agent PASS, người vận hành promote các backend: userauth 557cdf8595, post 86894b5d7c, comment 5dbd5bc87f; cả ba Healthy. Gateway còn Paused, active 6888b6c464, preview 8f45fd575; frontend giữ Healthy tại 769985674d.

Script đăng ký/đăng nhập qua gateway preview rồi gửi GET /api/post/getAllPosts với traceparent sampled. Ảnh Grafana xác nhận trace d567edb55f877b17ac420fc9c8b40486, HTTP 200, Services=2, Spans=6: gateway GET posts 27.03ms → HTTP client GET 19.79ms → postservice GET /api/post/getAllPosts 8.62ms → repository 3.87ms → Hibernate SELECT 3.05ms → JDBC SELECT postdb.post 1.04ms. Quan hệ cha/con trong cùng trace chứng minh propagation từ gateway qua HTTP tới Post và JDBC. Signup/login là request riêng, không yêu cầu UserAuth xuất hiện trong trace đọc bài này.

Đây là nghiệm thu đường trace và chức năng ở tải nhẹ, chưa phải benchmark hoặc nghiệm thu SLO. Còn chờ promote gateway preview 8f45fd575, kiểm trạng thái toàn ứng dụng và smoke HTTPS khi cả bốn Java service đang active với Agent.

### Hoàn tất nghiệm thu Java Agent trên active

Người vận hành promote gateway và xác nhận năm Rollout Healthy/Ready=1: api-gateway-server 8f45fd575, blog-client 769985674d, commentservice 5dbd5bc87f, postservice 86894b5d7c, userauthservice 557cdf8595. Application blogapp-dev Synced/Healthy. Người vận hành xác nhận riêng smoke HTTPS sau khi promote gateway bật Agent đã PASS; phân biệt với bài HTTPS trước khi bật tracing.

Đã nghiệm thu: Agent 2.34.0 nạp ở bốn app, HTTP/JDBC Post preview, propagation Gateway → Post → JDBC cùng trace, CRUD/JWT/ownership trên preview, promotion có kiểm soát và smoke HTTPS trên active. Sampling dev hiện vẫn là 1.0; chưa nghiệm thu log correlation, overhead dưới tải, độ bền trace sau restart/restore hoặc SLO. Ưu tiên tiếp theo là liên kết trace với log Loki, sau đó đánh giá sampling và tài nguyên bằng dữ liệu đo. Docs cập nhật trong working tree; chưa commit/push các bằng chứng vận hành mới.

### Chuẩn bị liên kết log và trace — 11/12/2026

Các bằng chứng tracing và hồ sơ troubleshooting phía trên đã được commit trong PR #27, merge d781384f91f3b04c2bd33ef50d382dbaa99c6aff; CI PASS. Dòng chưa commit/push ở mốc trước là trạng thái lịch sử, không phải trạng thái mới nhất.

PR #28 merge 9c81116b6f21b3a06dea9744759962fbee9cf5f1, CI run48750713170 PASS: Loki derived field lấy trace_id từ dòng log và liên kết datasource tempo; Tempo tracesToLogsV2 ánh xạ service.name sang service_name, lọc namespace blogapp-dev và Trace ID, mở rộng cửa sổ hai phút trước/sau span. Biến Grafana giữ dạng escape $$ trong provisioning.

PR #29 merge da68ba1f62ca777b4acde19b3a379f8dd51e2b9d, CI run48751740032 PASS: helper tracing thêm LOGGING_PATTERN_LEVEL in trace_id/span_id/trace_flags từ Logback MDC. App/config Helm lint/render đã đạt; biến chỉ ở bốn container app Java, không ở init/migration/frontend; tracing disabled cho manifest giống baseline. Chưa có output live xác nhận rollout mới hoặc reload datasource cho hai PR này; không coi merge/CI là bằng chứng nghiệm thu runtime.

Đã chuẩn bị đề xuất ApiRequestLoggingFilter: gateway dùng WebFilter với Mono.defer, ba backend dùng OncePerRequestFilter. Logger ghi event=http_request_received và method cho API /api/, bỏ qua management endpoints; không ghi URL/query/header/body hoặc tự gắn trace_id. Giữ nguyên delegation và lỗi downstream. Đây là event nhận request, không phải access log xác nhận response hoàn tất hoặc đo latency.

Đề xuất được thử offline bằng JDK17 trên bản sao tạm của bốn module, không sửa source thật: 12 unit tests PASS, ba test/module cho log API không chứa dữ liệu request nhạy cảm, bỏ qua management và giữ lỗi downstream; test gateway còn kiểm log chỉ phát sinh khi subscribe. Các test không chạy Java Agent, không chứng minh MDC hoặc correlation end-to-end. Còn chờ người vận hành thêm code/tests, full verify/Compose smoke, source PR/CI/release, sau đó kiểm preview và liên kết Loki↔Tempo bằng request thật trước promote.

### Request logger đã được bổ sung và kiểm thử local

Theo yêu cầu triển khai trực tiếp của người vận hành, đã hoàn thiện bốn ApiRequestLoggingFilter và bốn test class trong repo source trên feat/api-request-logging; giữ hai implementation gateway/Post người vận hành đã nhập. Full scripts/verify.sh trên working tree với JDK17 PASS: 44 policy tests, 44 Java unit/integration tests gồm 12 test logger mới, các coverage gate, hai frontend tests và production build. npm còn hai moderate findings đã được ghi nhận trước đó; không đổi dependency/scan policy.

Đã rebuild bốn image Java và chạy docker compose up --build -d --wait; sáu container healthy. scripts/smoke-test.sh PASS cùng-origin signup/login, CRUD post/comment, malformed JWT, ownership và cleanup post/comment; còn hai synthetic smoke accounts trong database local.

Kiểm thêm MDC bằng Agent thật trên bốn container local với override tạm, LOGGING_PATTERN_LEVEL giống GitOps và cả ba OTLP exporter tắt. Gửi ba HTTP200 qua frontend/gateway, đọc log event=http_request_received và xác nhận Trace ID khớp giữa gateway và từng backend: UserAuth 11d156591a2ff44043ceff1f95204552, Post d44b6d383b56ff7f08d90ab9cdc33c9f, Comment 6da04180bc6b4d62cc2907349f60b133. Các event có span_id hợp lệ và sampled flag. Kiểm này chứng minh local Agent/MDC và Trace ID nhất quán, không chứng minh trace được ingest vào Tempo hoặc liên kết Grafana đã hoạt động trên dev.

Đã khôi phục môi trường Compose gốc sau bài Agent, sáu container healthy và giữ nguyên volume MySQL. Source CHANGELOG được cập nhật bằng kết quả thật. Còn chờ commit/push, source PR/CI/release và kiểm preview/correlation trên dev trước promote; chưa có thay đổi AWS/Kubernetes trong batch này.

### Request logger đã qua PR CI

Đã commit/push source 98e7166ab0060c8360a5e5486f6ee117fa3d43b9 và mở [source PR #20](https://github.com/Vinh5905/blog_app_microservices/pull/20). [CI run48756173038](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48756173038) hoàn tất success tại đúng head: bốn Java verifies, Backend test gate, frontend gate, bốn Sonar analyses và Sonar quality gate, Trivy source/image, Gitleaks đều PASS. Sonar báo 100% coverage trên new code của cả bốn module; không nhầm với tổng project coverage.

Ba job publish application images, publish migration images và Open dev GitOps PR bị skip ở event pull_request đúng thiết kế; kết quả PR không chứng minh image release đã xuất bản. PR #20 đã chuyển từ draft sang Ready for review, chưa merge ở mốc kiểm tra. Còn chờ merge source, main release và GitOps image-update PR, rồi nghiệm thu preview/Loki↔Tempo trên dev trước promote. Không có thay đổi code hoặc thao tác cluster trong lần kiểm CI này.

Source PR #20 sau đó đã merge tại bbb17666abfab940483f5adcbbbbf7b74aa13ebe. Main run48757499484 được kích hoạt theo event push; đang theo dõi phát hành và GitOps image-update PR. Merge source không tự chứng minh tám image đã publish hoặc môi trường dev đã cập nhật.

Main attempt1: các Java/frontend/Sonar/Gitleaks/Trivy gate PASS. Đọc artifact Trivy16508350197 xác nhận năm app report không có HIGH/CRITICAL tại lần scan này. Publish verified images thất bại ở cosign sign gateway vì POST https://rekor.sigstore.dev/api/v1/log/entries trả HTTP500, unexpected result from transparency log. Bước upload completed release manifest bị skip; migration publication và GitOps PR cũng skip. Đây là bằng chứng lỗi lời gọi Rekor trong run, không suy ra một sự cố toàn cầu hoặc code logger sai.

Đã đối chiếu main vẫn đúng source SHA và yêu cầu rerun-failed-jobs, GitHub trả201, run sang attempt2. Giữ gate và signature verification, không dùng tlog-upload=false hay bỏ qua lỗi ký. Chưa có verified release hoàn chỉnh ở mốc attempt1 dù gateway image có thể đã push trước khi ký lỗi.

Attempt2 cũng thất bại tại cosign sign cùng gateway digest daef59f0e82811692610cc89ac0048c8aab356f2acf8941cf6a95c2c6e8b0dbd: Rekor API v1 trả HTTP500, unexpected result from transparency log; job149893687013. Publish migration và Open dev GitOps PR tiếp tục skip. Không retry vô hạn, không sửa code logger hoặc hạ security gate theo lỗi này. Chưa có completed release manifest cho run48757499484 nên không đưa digest push dở vào GitOps hoặc promote preview mới.

Đối chiếu [thông báo Sigstore về Rekor evolution](https://blog.sigstore.dev/rekor-evolution/) không cho cơ sở kết luận Rekor v1 đã bị tắt hoặc bắt buộc đổi endpoint; thông báo hardening tháng11 cũng nêu Cosign thông thường không cần thay đổi. Trang status được truy cập có mốc cập nhật cũ hơn thời điểm lỗi nên không dùng nó để phủ nhận HTTP500 trong log hoặc khẳng định outage toàn cầu. Nguyên nhân bên trong dịch vụ/khả năng tương thích vẫn chưa được chốt. Cần kiểm lại dịch vụ rồi retry phần publish trên source/release còn hợp lệ; có thể tiếp tục nghiệm thu dev chỉ sau khi publication, signing và GitOps PR đều đạt.


### Signing retry attempt 3 — 12/12/2026

Run48757499484 attempt3 thất bại tại UserAuth provenance: Cosign không decode được JSON khi lấy GitHub OIDC token (invalid character u), khác lỗi Rekor500 của hai attempt trước. Migration/GitOps PR tiếp tục skip; chưa có logger release hoàn chỉnh. Đã chuẩn bị helper retry giới hạn cho publisher app/migration và thử trong review tree tạm: 51 Python policy tests PASS, migration step bash -n PASS; chưa sửa source thật, chưa chạy ký/OIDC thật hoặc full application verify cho đề xuất này. Chi tiết/boundary trong troubleshooting/44-cosign-rekor-http-500.md. Run cũ không nhận code retry mới; chờ copy/review/merge và release run mới trước nghiệm thu Loki–Tempo trên dev.


Bản retry sau đó đã được áp dụng theo yêu cầu: source commit f61c859, draft PR #21. Full verify PASS (52 policy, 44 Java không skip, hai frontend tests/build), YAML/Bash/diff checks PASS. Backend CI tự chạy theo pull_request: run48856355635 đang chạy ở mốc kiểm tra; chưa coi là remote OIDC/Rekor recovery hoặc logger release thành công. Chi tiết nằm trong hồ sơ troubleshooting44.


### Publication đã phục hồi — chờ GitOps PR31

Source PR21 merge e947c8b; main run48857934698 attempt1 hoàn tất success đủ18jobs. Đã đối chiếu artifact: năm app signature/SBOM/provenance verified và ba migration signature evidence, tám digest khớp GitOps PR31 head3cf5a44. PR31 chỉ đổi release-values.yaml, Helm render gate PASS và mergeable; đang chờ người vận hành merge. App/migration log không có marker retry, nên chưa chứng minh helper đã phải retry trong run này. Chưa có bằng chứng dev sử dụng logger mới hoặc correlation Loki–Tempo đã nghiệm thu sau release này.


### Backend green request logger/correlation đã xác minh — 12/12/2026

GitOps PR31 đã sync revision011df05f85fc57ab565a2b102ba57c09ff22f63e. Người vận hành báo smoke trực tiếp backend preview PASS sau khi kiểm preview Service selector và Pod Ready; bài test dùng frontend preview nhưng gọi API trực tiếp UserAuth/Post/Comment preview, không qua gateway preview. Năm Rollout vẫn Paused trước promotion; giảm worker chưa thực hiện.

Read-only SSM d3366c2b-299f-4a85-9f45-8f4f8982b86e kiểm log app trên đúng preview hash và query Tempo/Loki qua ClusterIP. Ba backend đạt logger event=http_request_received với trace_id/span_id hợp lệ, Tempo resource service.name khớp và mỗi trace có ít nhất một log Loki matching namespace/blogapp-dev và service_name:

- UserAuth5995b996c7: trace b175337f6159eaa38bcd873ab74297a4, span82ec780f2a74a0fe.
- Post779b785f69: trace f176e02b2602f6a0f89cc935bb3a9447, spande25534839815e81.
- Comment5b4976bd5f: trace496e8b3672e1b688a35d48349d43abba, spanc40033ba835ada00.

Audit tổng thể trả Failed vì gateway preview6dd7fd44d chưa có request event trong cửa sổ đọc. Đây chưa phải bằng chứng logger gateway lỗi: bài smoke trực tiếp chưa tạo traffic qua gateway green. Không ghi PASS cho cả bốn hoặc propagation xuyên service. Chưa có bằng chứng Grafana click-through cho release này. Bước tiếp: người vận hành promote ba backend đã smoke PASS, kiểm gateway preview qua routed APIs, xác minh cùng trace gateway/backend rồi promote gateway/frontend có kiểm soát; chờ old replicas scale0/HTTPS và đánh giá capacity trước scale-in.


Người vận hành sau đó xác nhận ba backend Healthy và active=preview: Comment5b4976bd5f, Post779b785f69, UserAuth5995b996c7. Gateway vẫn Paused6669dcb4dd→6dd7fd44d, frontend Paused769985674d→7557d5d787. Bước được chuẩn bị tiếp là smoke qua gateway preview, trong khi kiểm HTML qua frontend preview; mọi API giữ BLOG_URL trỏ gateway preview và không rewrite sang backend trực tiếp. Chưa có kết quả gateway smoke/cross-service correlation hoặc promotion gateway/frontend cho release này. Ba worker vẫn giữ nguyên trong quá trình nghiệm thu.


### Gateway green propagation và log correlation PASS — 12/12/2026

Người vận hành xác nhận smoke gateway preview PASS: frontend preview được kiểm HTML, toàn bộ API CRUD/JWT/ownership đi qua gateway preview đến backend active mới. Read-only SSM f05bda0d-9eb1-45d9-be3f-089c5b2f605c Success đối chiếu request log trên đúng gateway6dd7fd44d và ba backend mới: mỗi cặp có cùng Trace ID; Tempo trả trace có cả hai service.name, Loki trả log của cả hai service_name trong namespace blogapp-dev.

- Gateway→UserAuth5995b996c7: trace48aa1b30918f2818deb05bd4a5f96964.
- Gateway→Post779b785f69: tracefc5b4d4e3c5b7ef5e90b4dd28ae97426.
- Gateway→Comment5b4976bd5f: trace907c6443061e1db71692229bab4a7c0a.

Đây là bằng chứng live API về logger/MDC, propagation và ingestion/search cả trace và log; chưa kiểm thao tác click derived-field/tracesToLogs trong Grafana UI cho release này, chưa benchmark/restore. Không ghi thiếu gateway event của bài smoke trực tiếp trước đó thành lỗi logger.

Bước tiếp được hướng dẫn: người vận hành promote gateway6dd7fd44d và frontend7557d5d787, chờ ReplicaSet blue cũ scale0 theo delay180s, chạy HTTPS smoke và đọc RAM/request mới. Chưa promote, giảm worker hoặc xác nhận HTTPS cho release này tại mốc ghi nhận.


### Promotion và HTTPS release logger hoàn tất

Người vận hành xác nhận gateway6dd7fd44d và frontend7557d5d787 đã promote; năm ReplicaSet blue cũ scale0. Full smoke HTTPS trên dev PASS: frontend, signup/login hai tài khoản, CRUD post/comment, malformed JWT401, ownership403 và cleanup post/comment. Năm Rollout Healthy/desired=current=up-to-date=available=1, Application Synced/Healthy. Đây là nghiệm thu chức năng ở tải nhẹ cho release GitOps011df05, không phải benchmark/SLO.

Theo yêu cầu giảm còn hai worker, đã drain worker1b188 (i-06fa9d03ab97958dd) bằng eviction/PDB, giữ PVC. SSM6d8671b8-82ee-495e-a20c-57e3d0ac2654 Success; SSM ecc451e0-ad4e-49f4-8997-383f5de954e6 Success xác nhận mọi workload Ready trên hai node còn lại, năm PVC Bound, không attachment trên node drained. Tempo chuyển sang1b202 với đúng EBS vol-0aa6b28260781e28f; AWS API xác nhận attached vào i-02c6d0922d4235bfb. Trace fc5b4d4e3c5b7ef5e90b4dd28ae97426 trước khi chuyển vẫn truy vấn được sau restart. Grafana databaseok, Prometheus/Alertmanager/Loki/Tempo readiness và public HTTPS đều200. RAM snapshot remaining1a70%/1b61%; chưa benchmark tải.

Đã yêu cầu ASG terminate đúng instance drained với decrement desired2→1, activity6ca6899a-ec0c-0ca4-de77-2e4a0c1a0a88. Tại mốc ghi nhận đang theo dõi lifecycle/termination; chưa ghi hoàn tất hai worker cho đến khi AWS và Kubernetes được kiểm tra cuối. Không apply Terraform working tree, không force detach/delete PVC, không thay Secret hoặc release digest trong thao tác scale-in.


### Scale-in về baseline hai worker đã hoàn tất

AWS activity6ca6899a-ec0c-0ca4-de77-2e4a0c1a0a88 Successful/100: instance1b188 terminated, rootEBSvol-0b49c4ded335f9ae3 deleted. ASG1a/1b đều min1/desired1/max2 và đúng một worker InService/Healthy. SSMdd1aedf0-9db0-40b7-8f1d-163471417b27 Success dọn Node cũ chỉ sau khi AWS đã terminated/không volume, xác nhận còn control plane + worker1a229 + worker1b202 đều Ready và không pressure. Tất cả workload Ready; năm Rollout Healthy/một replica, BlogApp Synced/Healthy; năm PVC Bound và năm VolumeAttachment attached=true; bốn app scrape job up1, publicHTTPS200. Worker RAM snapshot70% và65%, không phải benchmark.

Full smoke HTTPS sau khi chuyển Pod SSM3334eb45-1b74-48f4-b041-3d7fa6428a23 PASS, bao gồm JWT/ownership và post/comment cleanup. Hai synthetic accounts còn lại; script tạm đã dọn. Tempo vẫn đọc được trace cũ sau chuyển đúng EBS sang node1b202. Bằng chứng này xác nhận một lần di chuyển Pod/PVC và lưu trace, không thay thế backup/restore drill hoặc cam kết không mất dữ liệu trong mọi sự cố. Chi tiết capacity/lifecycle trong blog-infra/docs/dev-power-state.md. Chưa kiểm Grafana click-through mới, load/sampling/overhead, HPA/CA hoặc backup/restore; chưa xác định trigger heartbeat cũ.


### Grafana UI: Loki → Tempo mở đúng trace

Người vận hành gửi ảnh Grafana Explore split Loki|Tempo sau hướng dẫn click View trace. Loki đang lọc trace_id=fc5b4d4e3c5b7ef5e90b4dd28ae97426; Tempo mở đúng ID đó, root api-gateway-server DELETE posts HTTP204, Services2/Spans11, duration28.98ms; có PostService DELETE /api/post/deletePost/{postId} và các repository/JDBC/transaction spans. Đây là bằng chứng UI mở đúng trace từ log; màu span của PostService không tự chứng minh lỗi vì ảnh cho HTTP204. Chưa có ảnh/output xác nhận nút Related logs hoặc Logs for this span mở ngược về Loki với đúng Trace ID; giữ chiều Tempo→Loki pending.


### Grafana UI: Tempo → Loki đã xác nhận, hoàn tất liên kết hai chiều

Ảnh tiếp theo của người vận hành sau click Related logs cho thấy query ref t2l:custom tự sinh: {namespace="blogapp-dev", service_name="api-gateway-server"} |= "trace_id=fc5b4d4e3c5b7ef5e90b4dd28ae97426". Loki trả một dòng ApiRequestLoggingFilter event=http_request_received method=DELETE, trace_id đúng, span_id/trace_flags hiện diện. Một dòng phù hợp vì query chỉ chọn service gateway, không phải cả hai service. Cửa sổ query bao quanh thời điểm span (khoảng02:58–03:02 theo UI), phù hợp provisioning time shifts ±2m.

Đã có bằng chứng UI cả Loki→Tempo và Tempo→Loki cho cùng trace; giữ bằng chứng API trước đó về cả ba cặp gateway/backend. Luồng debug log–trace cho release này đã nghiệm thu ở tải nhẹ. Phần observability còn lại: unit tests/controlled evaluation cho ba rule thật, baseline load/sampling/resource overhead, durability/restore và SLO; Slack delivery FIRING/RESOLVED đã có bằng chứng riêng, chưa thay thế nghiệm thu rule thực tế. HPA/CA và blue-green analysis/rollback là các chặng tiếp, không ghi đã hoàn tất chỉ từ UI correlation.


### Baseline rule và đề xuất offline unit tests

Người vận hành đọc /api/v1/rules xác nhận BlogAppMetricsUnavailable, BlogAppHighHttp5xxRate và BlogAppHighHttpLatency đều health=ok/state=inactive. Đây là bằng chứng nạp/evaluate bình thường, không tự chứng minh threshold/for/false-positive hoặc Slack delivery của từng rule.

Đã chuẩn bị đề xuất ci/test-alert-rules.py trong review tree tạm, chưa sửa code/CI thật. Runner trích đúng monitoring/blogapp-alerts PrometheusRule từ source hoặc manifest Kustomize, sinh dữ liệu/expected alerts độc lập và dùng pinned promtool3.16.0 (image digest e04987641b57704f408e31f6373ba4138ecf27cb4a165d24aabb6c38fddd0f06), Docker networknone. promtool check rules và test rules PASS29 scenarios cả khi đọc file rule nguồn và output Kustomize thật.

Coverage: cả bốn service down/absent và for2m; một target blue-green khỏe thì không alert; transient scrape failure và recovery; 5xx threshold/traffic>=20/for2m, 401/actuator/namespace exclusion, zero traffic, weighted aggregation/counter reset; p95>1s/for5m, low traffic/management exclusion/transient/recovery. Mỗi checkpoint kiểm cả ba alert để phát hiện alert ngoài mong đợi; annotations/labels cố định theo yêu cầu, không lấy expected output từ actual rule. promtool mô phỏng thời gian, không cần sleep các khoảng for thật.

Mutation checks trên bản sao tạm đã reject năm regression: availability for2m→1m, max→min, 5xx5%→20%, bỏ minimumtraffic20→0 và latency1s→3s. Đề xuất CI chỉ thêm một step sau Validate exported dashboard/trước Scan Kubernetes manifests, gọi runner với rendered/monitoring.yaml; YAML parse và so sánh chỉ thêm step PASS. Không truy cập cluster, không gửi alert/Slack, không sửa rule live hoặc code repo. Còn chờ người vận hành copy/test/push, PR CI và bài kiểm controlled detection/routing của rule thật; unit test không thay live alert delivery.


### Người vận hành đã thêm offline rule tests

Trên branch test/blogapp-alert-rules, người vận hành thêm ci/test-alert-rules.py và CI step. Local run do người vận hành cung cấp PASS29 scenarios. Đã review actual file: fixture và pinned image khớp đúng bản đã thử; chạy lại actual runner với output Kustomize thật PASS29. Bản sao rule sửa max→min làm runner trả nonzero, chứng minh lỗi rule sẽ chặn CI. Workflow YAML parse PASS; step nằm sau render monitoring, setup Python và Install Checkov, trước scan manifests, nên dependencies/input đã có sẵn. Không cần đổi vị trí chỉ vì step đang đứng trước Validate exported dashboard.

Code/CI chỉ bổ sung tests, không sửa rule live, application hoặc resource AWS. git diff --check PASS; cảnh báo LF/CRLF của hồ sơ43 không phải lỗi whitespace. Chưa commit/push hoặc có PR CI cho batch này tại mốc review; hướng dẫn tách commit code/tests và commit các bằng chứng docs đã cập nhật.


### PR32 CI phát hiện thiếu quyền traverse/read trên Linux

Người vận hành push code/tests c87c6eb và docs031064c; đã mở draft GitOps PR32 tại đúng head031064c7099b44afa80ef1f9ef77e29d293a0dcc. Run48873691043/job150296643158 failure tại Test BlogApp alert rules: promtool stat rules.yaml permissiondenied. Render/setup/Python/Checkov install đạt; scan Checkov chưa chạy vì teststepfail. Thư mục TemporaryDirectory0700 của runner không cho image user nobody65534 đọc qua bind mount; local Windows pass không kiểm được khác biệt này.

Đã chuẩn bị chmod directory0755/files0644 sau khi ghi hai file test, giữ non-root/readonly/networknone. Lab Linux với owner1001 và process nobody tái hiện lỗi trước sửa, PASS3rules/29scenarios sau sửa; fixed proposal với manifest Kustomize thật cũng PASS29. Chưa sửa actual code repo theo quy ước người vận hành copy/paste; chờ copy/push để CI trên head mới. Chi tiết hồ sơ45; chưa coi PR CI xanh hoặc Checkov đã scan.


Theo yêu cầu kiểm/push bản sửa permission: đã chuyển chmod thành statements trước command list trong actual ci/test-alert-rules.py, kiểm ast.parse và chạy với actual rendered monitoring manifest:3rules/29scenarios PASS, diff checkPASS. Bản sửa giữ non-root/readonly/networknone và fail-closed; đang chuẩn bị push để CI Linux kiểm lại, chưa ghi CI xanh.


### Offline rule test PR32 đã merge

Đã kiểm PR32 merged tại8e3ea6d52a48d9357e72c20e4b3d3aaf7e8d66c5. Head sửa96dfde3335beaf3c981379f7b0b1f82f67e5e830 có CI48874997724 success:29promtoolscenarios, dashboard validator/Helm/Kustomize và Checkov24passed/0failed/0skipped/0parsingerrors trên41resources. Bản sửa quyền Linux của hồ sơ45 đã được xác nhận bằng CI thật; các đoạn chờcopy/push ở trước là mốc lịch sử.

Bước được hướng dẫn tiếp là controlled live test BlogAppMetricsUnavailable: dự kiến gây mất scrape management9090 riêng PostService trong khi giữ đường API8080, rồi khôi phục để chứng minh pending/firing/resolved và Slack. Cần preflight NetworkPolicy hiện có và Pod/Prometheus networking trước khi đưa policy test vì policy allow có tính cộng dồn. Chưa tạo fault, NetworkPolicy hoặc gửi alert trong batch xác nhận merge này; hai worker và live rule giữ nguyên.


### Live availability alert: FIRING đã tới Slack

Người vận hành chạy scoped PostService metrics drill, nhận PASS real rule FIRING after scrape failure và gửi ảnh Slack [FIRING] BlogAppMetricsUnavailable / Metrics unavailable for postservice / environmentdev / namespaceblogapp-dev. Đã có bằng chứng real scrape-failure detection qua Prometheus→Alertmanager→Slack, khác bài synthetic delivery trước. Chưa khẳng định restore/up1/RESOLVED; đang hướng dẫn xóa policy và kiểm điều kiện phục hồi. Timer fallback8m đã được script arm trước khi tạo policy. Hai rule HTTP5xx và latency chưa có live fault acceptance từ bài này.


### Live availability alert drill hoàn tất cả hai chiều

Người vận hành khôi phục scrape và gửi PASS up1/availabilityalertinactive, Podpostservice779b785f69-f6xzs vẫn1/1Running/0restarts, không còn NetworkPolicy trongblogapp-dev. Ảnh Slack xác nhận RESOLVED đúngBlogAppMetricsUnavailable/postservice/environmentdev/namespaceblogapp-dev, sau ảnhFIRINGđã ghi. Đã nghiệm thu live scrape-failure detection và FIRING→RESOLVED quaSlack, không chỉ synthetic delivery. Hai ruleHTTP5xx/p95 vẫn chỉ có29offline scenarios, chưa cólivefaultacceptance.

Bước tiếp đề xuất là smoke/baseline tải nhẹ bằngk6 để đo traffic/error/p95 và tài nguyên trên hai worker hiện tại, trước khi quyết định HPA thresholds hoặc blue-green analysis. Bắt đầu nhỏ để xác minh script/metrics, không coi vài chục request là benchmark/SLO hoặc bằng chứng tối đa chịu tải. Sau đó mới baseline có kiểm soát, analysis/rollback và HPA→CA; kiểm backup nền trước các bài lỗi có chủ ý, giữ restore drills trong phạm vi. Chưa tạo tải, thayreplicas hoặc tăngASG trong batch ghi nhận này.

Đã chuẩn bị script k6 đọc qua gateway: một lần login ở setup, chọn bài viết có sẵn, sau đó GET user/posts/comments với mặc định 1 VU/30 giây. Năm integration cases qua HTTP stub cục bộ đã xác nhận đường thành công và việc chặn login sai, dataset rỗng, HTTP 500, JSON sai cấu trúc. Chưa chạy tải live và chưa thêm JavaScript vào repo thay người vận hành. Xem [runbook k6](k6-dev-baseline.md), đặc biệt lưu console bằng tee thay vì `--summary-export`: phiên bản đã thử có thể ghi JWT trong setup_data của JSON export.

Người vận hành đã thêm actual script và chạy lượt live 1 VU/30 giây: 27 vòng hoàn tất, 81/81 checks đạt, HTTP failure 0/83 tổng và 0/81 request đọc. p95 user54,83ms/posts50ms/comments51,65ms, tốc độ đọc khoảng2,61req/s. Đã đối chiếu actual code với đề xuất. Chưa có số đo tài nguyên trong cùng cửa sổ hoặc kết quả baseline dài hơn; không suy ra capacity/HPA từ lượt nhỏ này. Bước tiếp được hướng dẫn là giữ 1 VU trong3phút và đối chiếu Grafana CPU/RAM/Hikari, chưa chạy tại mốc cập nhật docs.

Lượt1VU/3phút đã được người vận hành chạy:480/480checks,0/482HTTPfailures,160lượt mỗiAPI; p95user52,05ms/posts45,42ms/comments45,17ms. Dashboard rate gateway≈2,66req/s và mỗi backend≈0,89req/s phù hợp luồng gọi;5xx0% ở các điểm có dữ liệu. Snapshot hai worker CPU7%/4%,RAM73%/61%, không phải peak toàn test. Đã giải thích histogram rolling-window p95 khác k6 full-run/client timing; điểmComment≈740ms gần04:48 chưa đủ dữ liệu xác định nguyên nhân. Chi tiết và giới hạn ở runbook k6. Bước tiếp đề xuất3VU/3phút, chưa chạy/chưa thayAWS hoặc replicas.

Lượt3VU/3phút đã hoàn tất,END2026-12-11T22:01:14Z:1425/1425checks,0/1427HTTPfailures,475request mỗiAPI,read throughput≈7,86req/s. p95user65,91ms/posts57,72ms/comments55,78ms; maxHTTP652,98ms chưa xác định nguyên nhân. Snapshot worker CPU7%/5%,RAM73%/63%, không phải peak toàn lượt. Chưa có bằng chứng nghẽnCPU ở snapshot hoặc HTTPfailure ở workload đã đo; chưa kết luận capacity tối đa/pool khỏe. Bước tiếp là đối chiếu Hikari active/pending/max theo lịch sử đúng cửa sổ test và chốt PR cho script/docs; không tiếp tục tăngVU hay thayASG trong batch này.

Ảnh Hikari đã được cung cấp sau lượt3VU: Raw6series cho UserAuth/Post/Comment, pending0 vàmax5 mỗi service; đồ thị hiển thị khoảng04:53–05:07 giữ các giá trị này. Chưa cóactive nên không ghi utilization hay tổng connectionRDS; max là giới hạnpool, không phải số đang mở. Chốt baseline đọc nhỏ1–3VU trong phạm vi đã đo, chuẩn bị commit/push vàPRscript/docs. Không coi đây là capacity test hoặc nghiệm thuHPA.

## Kết quả sau các lượt baseline ngày 12/12/2026

[PR #33](https://github.com/Vinh5905/blog-gitops/pull/33) đã đưa k6 vào Git. Các mốc tiếp sau là [Analysis bốn Java service](bluegreen-analysis.md), [HPA trong lúc promote](gateway-hpa-bluegreen.md) và [Cluster Autoscaler](cluster-autoscaler.md). Sau lần thu hồi worker, monitoring trở về Synced/Healthy và HTTPS đạt. Những mốc này độc lập với bài restore dữ liệu còn chờ.
