# Hồ sơ troubleshooting BlogApp phục vụ phỏng vấn

**Green bị dừng trước Promote** · Kiểm tra hash của AnalysisRun và thời điểm lấy mẫu. Nếu ba mẫu đều đạt, kiểm tra lịch sử thao tác Abort thủ công. Đối chiếu [hai lần diễn tập PostService](../../README.md#kiểm-chứng-blue-green).

**Tra nhanh** · Webhook không cập nhật SHA → [đối chiếu log](../github-webhook-dev.md). Pod đứng khi bật dev → [Alloy Pending](52-alloy-pending-after-dr.md), [EBS CSI](49-ebs-csi-attach-403.md) hoặc [áp lực node](48-node-pressure-liveness.md). Dashboard lỗi → [kiểm tra Access và Tunnel](../cloudflare-tunnel-dev.md).

Cập nhật ngày **18/12/2026, giờ Việt Nam**. Có **53 hồ sơ**, mỗi lỗi/tình huống một file Markdown. Xem thêm [bảng tổng hợp buổi 11/12](BUOI-11-12-2026.md). Các kết quả phản ánh thời điểm kiểm tra ghi trong từng hồ sơ.

[48. Node pressure, liveness probes, Blue-Green](48-node-pressure-liveness.md)

## Cách sử dụng khi phỏng vấn

Đọc phần **Gợi ý trả lời phỏng vấn** để kể trong khoảng 45–90 giây, sau đó dùng phần bằng chứng để trả lời câu hỏi sâu. Kể theo thứ tự: bối cảnh và ảnh hưởng → giả thuyết → cách kiểm tra → thay đổi → kết quả → giới hạn còn lại. Điều chỉnh đại từ theo phần việc bạn thực sự trực tiếp làm và phần cùng người khác hỗ trợ; không học thuộc thành tích vượt quá thực tế.

## Bắt đầu ở đây: ôn ít nhưng hiểu sâu

Đọc **[PHONG-VAN.md — ba ca trọng tâm](PHONG-VAN.md)**. Không cần học thuộc 53 hồ sơ. Hai ca [MySQL](43-mysql-connection-budget-bluegreen.md) và [Autoscaler](46-autoscaler-self-eviction.md) giúp ôn thêm về capacity. Các ca CSR, CRD, CORS trước đây vẫn được giữ làm dự phòng theo chủ đề.

| Ưu tiên | Tình huống | Điều cần hiểu |
| --- | --- | --- |
| 1 | [Truststore/init chạy lại](41-rds-truststore-init-restart-alias.md) | Vòng đời emptyDir, idempotency, tái hiện và sửa đủ sáu workload |
| 2 | [Trivy/glibc/migration](40-trivy-glibc-runtime-migration.md) | Tám image artifact, PR/main khác scope, giữ security gate và release evidence |
| 3 | [Worker NotReady/Argo CD](12-worker-notready-reposerver-restart.md) | Dependency, Linux pressure, recovery, baseline đã deploy và RCA chưa chốt |

Ba hồ sơ trên có lệnh chi tiết và vấn đáp sâu. Các hồ sơ còn lại là kho tra cứu, không phải danh sách bắt buộc ghi nhớ. Lệnh giả định đúng nơi chạy và helper ở cuối README.

## Quy ước về bằng chứng và trạng thái

- **Đã khắc phục/kiểm chứng:** có kết quả nêu cụ thể trong từng file; không đồng nghĩa mọi tình huống tái phát đã được loại bỏ.
- **Đã khôi phục, chưa rõ nguyên nhân:** ghi đúng giới hạn, đặc biệt sự cố worker/SSM, image pull chậm và API/network transient.
- **Kiểm thử âm:** chủ động tạo lỗi trong fixture/Application thử để xác minh fail an toàn. Không kể thành outage hay tấn công thật.
- **Lỗi thao tác/môi trường:** vẫn có bài học nhưng không đánh đồng với sự cố production. Một số lỗi đến từ lệnh hướng dẫn ban đầu; hồ sơ không quy trách nhiệm cá nhân.
- Lệnh trong hồ sơ là ví dụ chẩn đoán, không tự chạy. Hàm k/dev_kubectl cần được định nghĩa trong đúng session; ID/node/hash lịch sử không phải mục tiêu thao tác mặc định hiện tại.
- Không lưu private key, webhook URL, password, JWT hoặc credential thật. Commit SHA/PR/run ID dùng để đối chiếu đúng phiên bản; không tự tạo bằng chứng còn thiếu.

## Danh mục

### Secrets và CMP

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [01. SOPS không giải mã được vì container thiếu age private key](01-sops-thieu-age-private-key.md) | Đã xử lý trong kiểm thử local |
| [02. SOPS từ chối ciphertext bị sửa](02-sops-ciphertext-bi-sua.md) | Kiểm thử âm đã đạt; không phải outage |
| [03. Helm template lỗi cú pháp phải làm renderer thất bại](03-helm-template-loi-cu-phap.md) | Kiểm thử âm đã đạt; không phải outage |
| [04. Argo CD ComparisonError do source.path không tồn tại](04-argocd-source-path-khong-ton-tai.md) | Kiểm thử âm đã đạt |

### Kubernetes và Argo CD

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [05. kubectl logs/exec lỗi TLS do kubelet chưa có serving certificate](05-kubelet-serving-certificate-thieu.md) | Đã khôi phục và triển khai auto-approver; renewal dài hạn chưa nghiệm thu |
| [06. GitHub webhook nhận HTTP 400 vì HMAC verification failed](06-webhook-github-hmac-400.md) | Đã khắc phục và nghiệm thu delivery |
| [07. Application Progressing vì Ingress chưa có status endpoint](07-ingress-khong-co-status-loadbalancer.md) | Đã khắc phục |
| [08. Application bị chặn vì AppProject chưa được bootstrap/cập nhật](08-appproject-chua-bootstrap-quyen.md) | Đã khắc phục ở namespaces, monitoring, Loki và Alloy |
| [11. Application Synced/Healthy nhưng operation vẫn Failed/Error](11-operation-cu-failed-health-hien-tai-healthy.md) | Đã xử lý cách quan sát và retry |

### Monitoring

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [09. Sync monitoring thất bại vì CRD annotation vượt 262144 bytes](09-monitoring-crd-annotation-qua-lon.md) | Đã khắc phục; bản sửa script đã commit |
| [10. Prometheus Operator Running nhưng không tạo Prometheus/Alertmanager](10-operator-running-nhung-khong-tao-statefulset.md) | Đã khắc phục |
| [37. Metrics cluster có dữ liệu nhưng thiếu metrics của ứng dụng](37-prometheus-app-metrics-security-registry.md) | Đã sửa source/release/PodMonitor, bốn target UP |
| [38. Grafana sidecar vẫn đọc cả Secret dù muốn chỉ đọc ConfigMap](38-grafana-sidecar-resource-key.md) | Đã sửa key và kiểm bản render |
| [42. Grafana login: Secret/database và khóa tạm thời](42-grafana-admin-secret-database-lockout.md) | Reset vào đúng DB, xác nhận log khóa tạm thời; đã đăng nhập lại |

### Kubernetes và AWS

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [12. Worker mất heartbeat, repo-server restart và Metrics API mất khả dụng](12-worker-notready-reposerver-restart.md) | Đã recovery, deploy resource/placement baseline và uncordon; trigger pressure chưa rõ |
| [13. Session Manager Standard_Stream không mở được và Run Command timeout](13-ssm-standard-stream-run-command-timeout.md) | Đã phục hồi sau reboot worker; nguyên nhân cụ thể chưa xác định |
| [14. Init, Job/Rollout timeout vì image pull chậm](14-image-pull-cham-postservice-init.md) | Bổ sung Post/UserAuth ngày 11/12; workload phục hồi, nguyên nhân đường tải còn mở |

### Ứng dụng và release

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [15. Port-forward preview thất bại vì dùng Rollout hash làm hostname](15-bluegreen-hash-khong-phai-ip.md) | Đã sửa cách truy cập preview |
| [16. Signup failed do cấu hình CORS không có origin dev và preview](16-signup-failed-cors-dev-preview.md) | Đã sửa, kiểm preview rồi promote |
| [17. Navbar mobile không mở/đóng đúng](17-mobile-navbar-collapse.md) | Bản sửa đã merge và release; không tự nhận là full UI regression |
| [41. Truststore lỗi alias khi init chạy lại](41-rds-truststore-init-restart-alias.md) | Đã sửa hai template, kiểm lặp Docker và nghiệm thu release/request |
| [43. MySQL hết kết nối khi blue-green cùng chạy](43-mysql-connection-budget-bluegreen.md) | Pool 5/1 đã deploy, smoke preview/gateway/HTTPS PASS, promote và cleanup blue hoàn tất ở tải nhẹ |

### Môi trường phát triển

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [18. npm build báo vite is not recognized trên Windows](18-vite-not-recognized.md) | Luồng build đã tiếp tục; thiếu log cài dependencies tại thời điểm lỗi |
| [26. unittest discover không import được thư mục /d/... trên Git Bash](26-python-unittest-msys-path.md) | Đã sửa verify.sh và kiểm 44 policy tests |
| [27. Local verify lỗi JaCoCo/Lombok vì dùng JDK 26 thay JDK 17](27-java-local-26-ci-17.md) | Local full verify đạt với JDK 17 portable; giữ JDK mặc định Windows 26 |
| [31. Lệnh shell hỏng vì sai thư mục, thiếu helper hoặc paste cả prompt](31-shell-cwd-helper-paste.md) | Đã sửa cách chạy; cần duy trì quy ước cho mỗi session |
| [39. Maven Launcher lỗi vì biến MSYS](39-maven-launcher-msys-no-pathconv.md) | Tái hiện A/B, bỏ biến trong scope Maven; không phải thiếu class trong JAR |

### CI và bảo mật

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [19. Maven/Trivy dependency resolution thất bại vì HTTP 429](19-maven-central-http-429.md) | Đã cấu hình mirror và kiểm chứng các lần CI sau |
| [20. Flyway image bị security gate chặn](20-flyway-image-security-gate.md) | Đã vá image và nghiệm thu migration; scope từng scan phải phân biệt |
| [21. Gateway route test sai cổng backend thử nghiệm](21-gateway-route-test-port.md) | Đã sửa và kiểm năm Gateway tests |
| [22. Trivy tiếp tục chặn frontend sau bản vá dependency đầu tiên](22-trivy-frontend-router-busybox.md) | Đã vá đủ theo policy và full PR CI đạt |
| [23. Docker build lỗi vì Alpine không còn package version đã pin](23-alpine-package-pin-khong-con.md) | Đã sửa pin và base |
| [36. Checkov CI xanh nhưng baseline vẫn có failed checks](36-checkov-baseline-xanh-nhung-con-findings.md) | Gate áp dụng cho tập policy đã chọn; baseline còn findings |
| [40. Trivy/glibc và image migration bị bỏ sót](40-trivy-glibc-runtime-migration.md) | Vá đủ runtime, scan/release đạt; PR migration gate chưa thêm |

### CI và release

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [24. Publish image lên GHCR lỗi EOF sau khi các gate đã xanh](24-publish-ghcr-eof.md) | Đã phục hồi bằng retry failed jobs |
| [25. Job Open dev GitOps PR fail ở GitHub compare API](25-gitops-pr-compare-api-failed.md) | Đã phục hồi bằng retry có đối chiếu release |
| [44. Cosign ký image lỗi Rekor HTTP 500 và OIDC JSON](44-cosign-rekor-http-500.md) | Bounded retry có test; main release, GitOps và preview/HTTPS/correlation đã đạt; run xanh không có marker retry |
| [45. Promtool PASS Windows nhưng CI Linux permission denied](45-promtool-linux-temp-permissions.md) | Đã sửa chmod0755/0644, CI Linux29scenarios/Checkov PASS; PR32 đã merge |
| [46. Autoscaler tự di chuyển khi thu hồi worker](46-autoscaler-self-eviction.md) | Controller mới đếm lại 5 phút. AWS giảm còn 2 worker, HTTPS PASS |
| [47. CrashLoopBackOff ở init và app](47-kubernetes-crashloopbackoff.md) | So sánh truststore trùng alias với MySQL hết kết nối, lệnh kiểm tra và câu hỏi phản biện |
| [49. FailedAttachVolume và IAM 403](49-ebs-csi-attach-403.md) | Static PV, VolumeAttachment và điều kiện tag CSI |
| [50. Đổi IP control plane khi restore etcd](50-dr-control-plane-identity.md) | DR dev 16/12/2026 |
| [51. Terraform muốn đưa máy cũ trở lại NLB](51-dr-terraform-target-drift.md) | DR dev 16/12/2026 |
| [52. Alloy Pending dù worker khác còn RAM](52-alloy-pending-after-dr.md) | DR dev 16/12/2026 |
| [53. Grafana distroless](53-grafana-distroless-exec.md) | Xác định mount khi container thiếu shell |
| [28. Không thấy workflow sau push: phân biệt trigger, job filter và trễ GitHub](28-workflow-khong-chay-filter-docs.md) | Đã phân biệt trigger/filter và hoàn tất CI liên quan |

### Terraform và Git

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [29. Terraform init bị chặn bởi allowed_account_ids](29-terraform-sai-aws-account-profile.md) | Đã chọn lại credential và validate thành công |
| [30. git push báo src refspec does not match any](30-git-push-src-refspec.md) | Đã sửa nhánh push và đưa thay đổi qua PR |

### Helm và Windows

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [32. Helm render báo thiếu bitnami-index.yaml trong cache](32-helm-cache-bitnami-index.md) | Đã cập nhật repo cache và render tiếp |
| [33. Helm Windows không đọc được đường dẫn /tmp của Git Bash](33-gitbash-windows-temp-helm.md) | Đã sửa đường dẫn, render thành công |

### Helm và observability

| Hồ sơ | Trạng thái / phạm vi |
| --- | --- |
| [34. Alloy chart render YAML lỗi do clusterRules rỗng](34-alloy-rbac-empty-list-template.md) | Đã sửa và nghiệm thu log end-to-end |
| [35. Tempo validate lỗi vì thiếu giá trị cờ config.verify](35-tempo-config-verify-flag.md) | Đã sửa lệnh; Tempo đã deploy Ready |

## Những việc còn mở ở mốc ghi nhận

1. Worker1a: đã deploy baseline requests/limits và topology mềm qua infra PR #13, uncordon và xác nhận ba node Ready. Process/device gây nghẽn chưa xác định, chưa chứng minh ngăn tái phát hoặc HA hoàn chỉnh; thiếu full live field dump tám container.
2. Tracing: datasource Tempo, OTLP Alloy, bốn Java Agent, trace gateway→Post/SQL và request logger đã nghiệm thu. Gateway với cả ba backend đã có cùng Trace ID trong log/Tempo/Loki; Grafana UI mở được cả Loki→Tempo và Tempo→Loki. Release mới đã promote, năm Rollout Healthy và HTTPS smoke PASS cả sau scale-in về hai worker. Sampling/capacity, overhead benchmark, durability/restore và SLO vẫn còn mở.
3. Logging: đã thấy log postservice trên Loki qua Grafana và Alloy Synced/Healthy. Chưa suy ra mọi namespace, mọi log đều không mất/trùng hoặc có buffering bền vững.
4. Slack: đã thấy FIRING/RESOLVED từ bài delivery test. Bộ promtool offline29 scenarios trên ba rule thật đã PASS local (for/threshold/low traffic/blue-green/recovery); chờ PR CI và controlled detection/routing test. Chưa coi offline test hoặc delivery test tạm là bằng chứng cả ba rule đã phát hiện lỗi ứng dụng thật và gửi Slack.
5. Truststore: script lặp đã thử Docker với UID 999/10001, release và request thật đã đạt; chưa chủ động thử re-execution init trên cluster đang phục vụ. Image pull chậm là lỗi riêng chưa có RCA.
6. Security: glibc đã vá và release đủ tám digest; build/scan migration trước merge PR là đề xuất chưa triển khai.

## Quy ước thực hành cho các hồ sơ trọng tâm

Các code block là runbook để đọc hoặc chạy có chủ đích; lần biên tập tài liệu này không chạy lệnh AWS/Kubernetes/GitHub, restart, migration hay gửi notification. Phần “đã xác minh” giữ bằng chứng lịch sử; lệnh bổ sung là cách tái kiểm tra, không tạo thành kết quả live mới.

- **Git Bash local:** repo GitOps ở D:/blog-gitops, source ở D:/blog_app_microservices. Thay đổi source phải qua PR và verified image release.
- **SSM control plane:** có kubectl admin.conf; helper k bên dưới chỉ dùng ở đây.
- **SSM worker:** dùng uptime/free/df/journal, không giả định có admin.conf.
- **Version historical:** số version chart, package hoặc JDK trong hồ sơ gắn bản đã debug. Đối chiếu revision hiện tại trước khi áp dụng, không downgrade hoặc bỏ scan để khớp ví dụ.
- **Lệnh thay đổi trạng thái:** approve CSR, sync, reboot, rollout và cập nhật dependency chỉ chạy sau các điều kiện ghi trong hồ sơ. Không chạy cả file như một shell script.

### Helper Kubernetes trên control plane

~~~bash
k() {
  sudo /usr/bin/kubectl \
    --kubeconfig=/etc/kubernetes/admin.conf \
    --request-timeout=30s "$@"
}
~~~

### Helper AWS trên Git Bash local

~~~bash
aws_dev() {
  aws --profile blogapp-dev --region ap-southeast-1 --no-cli-pager "$@"
}
aws_dev sts get-caller-identity
~~~

Đối chiếu đúng account dev trước thao tác; không in access key/token. Với instance ID nhập lại, kiểm role/tags, private IP và providerID, không chỉ trạng thái running.

### Sync manual có marker và báo lỗi sớm

Dùng trên SSM control plane cho Application manual đã review, dependency Ready, không có operation khác đang chạy. Tham số thứ hai là chart version nếu source là Helm, hoặc Git SHA nếu source là Git. Hàm này là mẫu runbook; không thay deployment ownership trong Git.

~~~bash
sync_reviewed_app() (
  set -eu
  application="$1"
  revision="$2"
  active_operation=$(k -n argocd get application "$application" \
    -o jsonpath='{.operation}')
  if [ -n "$active_operation" ]; then
    printf 'An operation is already present; inspect before retrying.\n' >&2
    return 1
  fi

  run_id="reviewed-sync-$(date -u +%Y%m%dT%H%M%SZ)-$$"
  k -n argocd annotate application "$application" \
    argocd.argoproj.io/refresh=hard --overwrite
  k -n argocd patch application "$application" --type=merge \
    -p "{\"operation\":{\"info\":[{\"name\":\"manual-run\",\"value\":\"$run_id\"}],\"sync\":{\"revision\":\"$revision\",\"syncOptions\":[\"ServerSideApply=true\",\"RespectIgnoreDifferences=true\"]}}}"
  k --request-timeout=150s -n argocd wait "application/$application" \
    --for="jsonpath={.status.operationState.operation.info[0].value}=$run_id" \
    --timeout=120s

  attempt=0
  while [ "$attempt" -lt 120 ]; do
    current_run=$(k -n argocd get application "$application" \
      -o jsonpath='{.status.operationState.operation.info[0].value}')
    if [ "$current_run" != "$run_id" ]; then
      printf 'Operation marker changed; stop and inspect.\n' >&2
      return 1
    fi
    phase=$(k -n argocd get application "$application" \
      -o jsonpath='{.status.operationState.phase}')
    case "$phase" in
      Succeeded)
        k -n argocd get application "$application"
        return 0
        ;;
      Failed|Error)
        k -n argocd get application "$application" \
          -o jsonpath='{.status.operationState.message}{"\n"}'
        return 1
        ;;
    esac
    attempt=$((attempt + 1))
    sleep 5
  done
  printf 'Operation did not finish within the observation window; inspect status.\n' >&2
  return 1
)
~~~

Hàm chờ đúng marker rồi mới đọc phase, tối đa khoảng 10 phút cộng thời gian API; timeout không tự hủy operation trên cluster. Succeeded vẫn phải đối chiếu health/resource theo từng hồ sơ. Nếu người khác khởi tạo operation mới trong lúc theo dõi, dừng và đối chiếu lại marker trước khi kết luận.

Nguồn cú pháp: [kubectl certificate approve](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_certificate/kubectl_certificate_approve/), [AWS reboot](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-reboot.html). Các kết quả vận hành vẫn dựa trên log/output lịch sử, không dựa chỉ vào tài liệu sản phẩm.

## Phạm vi tổng hợp

Các hồ sơ lưu những sự cố có dấu vết trong phiên làm việc/tài liệu hiện có; không biến checklist thiết kế trong kế hoạch thành lỗi đã từng xảy ra. Không tách riêng một lỗi chỉ có ảnh CI tổng hợp mà thiếu root log; ví dụ Backend/Sonar gate fail dây chuyền được giải thích trong hồ sơ lỗi gốc.

Cảnh báo Ansible reserved/deprecated variable tags, LF/CRLF và kubectl get nhiều loại resource với -w từng xuất hiện, nhưng không có bằng chứng chúng gây outage hay đã có bản vá nguồn hoàn chỉnh. Không đưa chúng thành câu chuyện khắc phục hệ thống lớn. Dashboard No data trước traffic hoặc Rollout Paused chờ promote cũng không tự là sự cố.

Tài liệu gốc: [nhật ký monitoring](../monitoring-dev.md), [CMP tests](../cmp-test-cases.md), [CSR](../kubelet-serving-csr.md), [auto-sync](../platform-auto-sync.md), [dashboard](../blogapp-dashboard.md), [Slack](../slack-alerts.md). Hồ sơ có tham chiếu source CHANGELOG/infra docs được đọc từ repo cùng workspace; không chèn liên kết tương đối sang repo khác vì GitHub không tự resolve chúng như một workspace local.
