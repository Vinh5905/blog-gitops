# 12. Worker mất heartbeat, repo-server restart và Metrics API mất khả dụng

- **Nhóm:** Kubernetes và AWS.
- **Trạng thái:** Đã khôi phục, triển khai requests/limits và placement baseline, mở lại scheduling; nguyên nhân gây nghẽn ban đầu vẫn chưa xác định.
- **Mốc:** sự cố 04/12 và tái phát 11/12/2026, giờ Việt Nam. Đây là bằng chứng lịch sử, không phải kiểm tra live lúc viết docs.
- **Ưu tiên phỏng vấn:** rất cao — hiểu dependency, đọc Linux pressure và phân biệt recovery với root cause analysis.

**Đọc nhanh:** phần đầu giữ diễn biến 04/12; phần bổ sung 11/12 cập nhật recovery mới nhất. Truststore và image pull phát hiện tiếp theo có nguyên nhân riêng ở [hồ sơ 41](41-rds-truststore-init-restart-alias.md) và [14](14-image-pull-cham-postservice-init.md).

## Triệu chứng và ảnh hưởng

Argo CD không generate manifest, báo connection refused tới repo-server:8081. Repo-server restart nhiều lần do liveness probe, worker có NodeStatusUnknown/taint unreachable, kubectl logs timeout và Metrics API not available.

## Nguyên nhân và mức độ chắc chắn

Đã chứng minh worker ngừng gửi status và repo-server bị kubelet restart vì probe thất bại. Node 4Gi chứa khoảng 30 Pod; workload tập trung ở 1a, nhiều Pod BestEffort. Chưa chứng minh nguyên nhân là OOM, thiếu đĩa, kernel hay mạng.

## Cách debug và khắc phục đã thực hiện

1. Kiểm Pod, EndpointSlice, describe node và lần termination; không suy luận OOM từ exit 143 hoặc tổng memory limits 218%.
2. Thử SSM và Run Command; khi không có phản hồi, đọc EC2 status checks và console output.
3. Cordon rồi reboot riêng worker 1a để phục hồi truy cập; không terminate hoặc force-detach EBS.
4. Sau boot đọc RAM/disk/inode và kernel boot trước. Giữ cordon, rollout restart riêng repo-server để Pod mới sang worker 1b.
5. Refresh và sync lại Tempo khi repo-server Ready.

## Kết quả đã xác minh và giới hạn

Ở mốc 04/12: SSM/Metrics API hồi phục; sau boot RAM available 2.5 Gi, disk 65%, inode 7%, bộ lọc kernel không có entry. Lần top tiếp theo 1a 70% RAM, 1b 24%. Repo-server mới ở 1b 2/2 Running, 0 restart; Tempo 1/1, PVC 10Gi Bound, Synced/Healthy. Worker 1a còn cordon ở mốc lịch sử đó. **Ngày 11/12 đã uncordon và xác nhận ba node Ready** sau các bước khôi phục bên dưới; chưa có bằng chứng sửa hết nguyên nhân gốc.

## Bài học và cách phòng ngừa

EC2 checks OK không chứng minh kubelet/application khỏe; tổng limits không phải usage. Reboot/di chuyển Pod là recovery, cần tiếp tục requests/placement, node diagnostics và theo dõi tái phát.

## Gợi ý trả lời phỏng vấn

> Em xử lý một worker chập chờn làm Argo CD và metrics cùng lỗi. Em truy từ dependency repo-server xuống node, cordon và reboot đúng worker, sau đó chuyển repo-server sang AZ còn lại rồi xác minh Tempo triển khai được. Em chưa kết luận OOM vì log chưa có bằng chứng; phần root cause và cấu hình phân bổ tài nguyên vẫn cần hoàn thiện.

## Lệnh chẩn đoán, khắc phục và xác minh

### Thu bằng chứng trước khi khôi phục

SSM control plane; chọn node từ danh sách hiện tại:

~~~bash
k get nodes -o wide
k top nodes
read -r -p "Affected node name: " affected_node
k describe node "$affected_node"
k get pods -A --field-selector "spec.nodeName=$affected_node" -o wide
k -n argocd get pods -l app.kubernetes.io/name=argocd-repo-server -o wide
k -n argocd get endpointslices \
  -l kubernetes.io/service-name=argocd-repo-server -o wide
~~~

Đọc log trước nếu kubelet còn phục vụ:

~~~bash
k -n argocd logs deployment/argocd-repo-server \
  -c repo-server --previous --tail=80
~~~

### Khôi phục có giới hạn

Chỉ reboot khi đã xác nhận đúng worker, ảnh hưởng workload, không có update hệ điều hành đang chạy và chấp nhận downtime. Giữ control plane hoạt động. Trên control plane:

~~~bash
k cordon "$affected_node"
k get node "$affected_node" -o jsonpath='{.spec.providerID}{"\n"}'
~~~

Trên Git Bash local, nhập instance ID lấy từ providerID, không dùng ID cũ trong câu chuyện:

~~~bash
read -r -p "Verified affected worker instance ID: " affected_instance
aws_dev ec2 describe-instance-status --instance-ids "$affected_instance" \
  --include-all-instances --output table
aws_dev ec2 reboot-instances --instance-ids "$affected_instance"
~~~

Khi worker đã phục hồi, nếu node khác đủ tài nguyên, selectors/tolerations phù hợp và 1a vẫn cordon, có thể chuyển repo-server bằng rollout. Kiểm Deployment đang dùng RollingUpdate và capacity trước:

~~~bash
k -n argocd get deployment argocd-repo-server -o jsonpath='{.spec.strategy}{"\n"}'
k -n argocd rollout restart deployment/argocd-repo-server &&
k --request-timeout=210s -n argocd rollout status \
  deployment/argocd-repo-server --timeout=180s
k -n argocd get pods -l app.kubernetes.io/name=argocd-repo-server -o wide
~~~

### Xác minh và điều kiện kết thúc

Theo dõi restart count, Node Ready/lease, metrics và một lần sync thật. Repo-server sang 1b không tự bảo đảm phân bổ các workload khác. Cordon không đuổi Pod hiện có. Sau khi đã xử lý và theo dõi ổn định, mới chủ động uncordon:

~~~bash
# Chỉ sau khi đã review điều kiện khôi phục, không chạy ngay như bước bắt buộc.
k uncordon "$affected_node"
~~~

Cấu hình requests/placement lâu dài phải sửa ở repo infra sở hữu Argo CD rồi review/deploy. Tại mốc 04/12 chưa có bản vá; cập nhật triển khai ngày 11/12 nằm bên dưới.

## Vấn đáp sâu: tách phục hồi dịch vụ khỏi nguyên nhân gốc

**Em biết chắc điều gì?** Worker mất heartbeat, repo-server nhiều lần bị restart vì liveness probe thất bại, đường SSM không phản hồi bình thường và application không gọi được dependency repo-server. Những bằng chứng này không chứng minh kernel OOM.

**EC2 checks OK có nghĩa gì?** Chúng cung cấp tín hiệu ở lớp hạ tầng/instance nhưng không phải health check của kubelet hay Argo CD. Vì vậy em đối chiếu thêm node conditions, leases, Pod state và API dependency.

**Memory limits 218% có phải đã dùng gấp đôi RAM?** Không. Đó là tổng limits cấu hình, không phải usage. Nhiều Pod còn không có requests/limits nên scheduler cũng không có đủ tín hiệu từ các workload đó. RAM sau reboot không chứng minh trạng thái RAM trước reboot.

**Cordon khác drain thế nào?** Cordon chặn scheduling Pod thường mới, không di chuyển Pod đang chạy. Drain chủ động eviction và liên quan PDB, emptyDir, StatefulSet/PVC; không dùng drain hoặc force-detach máy đang chập chờn theo phỏng đoán.

**Tại sao restart Deployment chuyển được repo-server?** 1a đang cordon, 1b phù hợp và đủ điều kiện scheduling, nên Pod thay thế được đặt ở 1b. Đây là kết quả đã quan sát, không phải bảo đảm rollout restart luôn chọn AZ khác.

**Bản sửa lâu dài đã có chưa?** Ngày 11/12 đã merge và triển khai baseline requests/limits cùng topology spread mềm qua infra PR #13. Cần tiếp tục kiểm live resources, đo tài nguyên/I/O và theo dõi tái phát; baseline này chưa chứng minh loại bỏ nguyên nhân gốc. Không nói “em sửa triệt để bằng reboot” hay “em đã có HA hoàn chỉnh”.

## Bằng chứng bổ sung ngày 11/12/2026

Worker mới AZ1a 10.10.10.31 tái diễn NotReady; repo-server liveness probe timeout/refused và kubelet gửi SIGTERM, last exit=143. Lấy log qua kubelet TLS handshake timeout; SSM StartSession báo Standard_Stream nhưng Run Command vẫn trả Success. Vì vậy không suy ra SSM Agent hoàn toàn ngừng hoạt động hoặc lỗi cấu hình chứng chỉ chỉ từ hai thông báo đó.

Chẩn đoán trước reboot ghi nhận load 29.48/18.16/11.96, available RAM khoảng 314MiB, các mẫu vmstat có b=24-31 và wa=52-64%. Root disk dùng 65%, còn khoảng 6.5GiB; kernel query OOM/hung-task/I/O-error trả No entries. Dữ liệu cho thấy nhiều tác vụ chờ I/O và bộ nhớ khả dụng thấp tại thời điểm đo, nhưng chưa xác định tiến trình hoặc thiết bị gây nghẽn, chưa có bằng chứng kernel OOM.

Cordon worker 1a và rollout restart chuyển repo-server sang worker 1b 10.10.11.6: Pod mới 2/2 Ready, EndpointSlice chỉ có endpoint mới ready=true. Tuy vậy application-controller còn 0/1 và argocd-server CrashLoop trên node 1a nên sync Alloy vẫn bị ảnh hưởng. Trùng pending-run/status-run và phase Running xác nhận operation đã được nhận; lỗi ComparisonError cũ không đủ mô tả trạng thái mới.

Người vận hành reboot riêng worker 1a, giữ cordon. Sau khi node Ready, graceful restart Redis/server và delete Pod application-controller chờ StatefulSet tạo lại; ba thành phần chuyển sang worker 1b và Ready. Không force-delete StatefulSet Pod hoặc detach EBS. Operation Alloy tiếp tục đạt Synced/Healthy/Succeeded.

Infra PR #13, merge 73b618e5d91df30809f65449cdabdee2d3da7746, bổ sung CPU/memory requests, memory limits cho tám container và ScheduleAnyway topology spread dùng nhãn chung Argo CD trên bảy workload. Render chart 10.17.1/Kubernetes 1.36.6 đã kiểm; người vận hành áp dụng playbook 50 và gửi bảy Pod mới Ready/không restart sau khoảng năm phút. Chưa có output kiểm toàn bộ live resource fields nên không thay thế kiểm tra đó bằng render evidence.

Sau phục hồi: worker 1a available RAM1.5GiB, load 0.21/0.34/0.39, b=0/wa=0 trong bốn mẫu mới; PSI memory0 và I/O gần0. Người vận hành uncordon và xác nhận ba node Ready. RAM worker 1a/1b trước uncordon khoảng65%/52%. Topology mềm ưu tiên số Pod, không bảo đảm chia đều RAM, không tự di chuyển Pod đang chạy và không thay cho theo dõi I/O hoặc kiểm tái phát.

## Phân tích sâu: tại sao lỗi Argo CD lan sang release Alloy?

~~~text
Application controller -> Service repo-server:8081 -> repo-server Pod -> render Helm/CMP
          |                                              |
          +-> Redis/cache và Kubernetes API              +-> node/kubelet/runtime
~~~

`ComparisonError ... connect: connection refused` xảy ra trước khi Argo CD có target manifests để sync. Service IP `172.30.196.176` là địa chỉ ClusterIP của dependency, không phải bằng chứng URL repository sai. Phải kiểm endpoint và Pod phục vụ Service; không sửa Helm values Alloy chỉ để hết lỗi kết nối này.

Ở lần 11/12, chuyển repo-server sang 1b đã tạo endpoint `ready=true` nhưng application-controller vẫn 0/1 và server/Redis còn phụ thuộc node 1a. Vì vậy **một dependency đã xanh chưa đủ chứng minh cả chuỗi reconcile chạy được**. Khi controller/Redis/server hồi phục, pending operation được xử lý và Alloy mới thật sự có Service ports `12345,4317,4318` cùng ba DaemonSet Pod Ready.

`pending-run` trùng `status-run` và phase Running cho biết controller đã nhận đúng operation mới. Một dòng lỗi cũ ở operation không thay việc đọc `.status.conditions`, `.status.reconciledAt`, `.operation` và trạng thái Pod hiện tại. Xem thêm [hồ sơ 11](11-operation-cu-failed-health-hien-tai-healthy.md).

## Đọc đúng các số liệu Linux đã dùng

| Chỉ số | Ý nghĩa trong ca này | Không được suy diễn |
| --- | --- | --- |
| Load 29.48/18.16/11.96 | Số tác vụ runnable hoặc chờ không ngắt được, trung bình 1/5/15 phút; rất cao trên máy 2 vCPU | Không phải CPU dùng 2.948% hay mọi tác vụ đều đang tính toán |
| `vmstat b=24–31`, `wa=52–64%` | Nhiều task bị block và tỷ trọng CPU time chờ I/O cao trong mẫu | Chưa chỉ ra chính xác EBS, image unpack hay process nào gây nghẽn |
| RAM available khoảng 314MiB | Dư địa bộ nhớ thấp ở thời điểm chẩn đoán | Không tự chứng minh kernel đã OOM kill |
| Disk 65%, còn khoảng 6.5GiB | Chưa thấy filesystem root đầy theo dung lượng | Không loại trừ IOPS/latency/inode hoặc lỗi thiết bị khác |
| Exit 143 | Thường là 128 + SIGTERM(15); log probe và shutdown giúp diễn giải | Không phải mã bằng chứng OOM; ngay cả 137 cũng cần reason/kernel evidence |
| Kernel query `No entries` | Bộ lọc trên phần log hiện có không tìm ra chuỗi lỗi đã chọn | Không chứng minh chưa từng OOM hoặc journal lưu đủ mọi boot |
| PSI memory avg=0, I/O gần 0 sau recovery | Áp lực đo được trong các cửa sổ gần đây đã giảm | Không mô tả trạng thái trước reboot và không bảo đảm ngày mai không tái phát |

Trong `free -h`, `available` ước lượng lượng RAM ứng dụng có thể dùng thêm, có tính phần cache có thể thu hồi; chỉ nhìn `free` nhỏ dễ báo động sai. Dòng đầu `vmstat 1 5` thường phản ánh trung bình từ boot; bốn dòng sau mới là các khoảng lấy mẫu một giây. Bộ số liệu sau khôi phục load 0.21/0.34/0.39, available 1.5GiB và b=0/wa=0 là bằng chứng **thời điểm đó bớt pressure**, không đo được nguyên nhân gốc.

## Runbook bổ sung: thu đúng evidence khi metrics/SSM không ổn

Trên **worker bị ảnh hưởng**, nếu SSM shell vào được. Đây là lệnh đọc, nên thu trước khi reboot nếu còn khả năng:

~~~bash
date -u
uptime
free -h
vmstat 1 5
df -h /
df -i /
cat /proc/pressure/memory
cat /proc/pressure/io
ps -eo pid,comm,stat,%cpu,%mem --sort=-%mem | head -n 16
sudo journalctl -k --since '1 hour ago' --no-pager \
  --case-sensitive=no \
  --grep='out of memory|oom-kill|killed process|hung task|I/O error' -n 60
sudo journalctl -u kubelet --since '30 minutes ago' --no-pager -n 80
~~~

Không thấy process gây nghẽn trong một snapshot không loại trừ sự cố đã qua. Nếu có `iostat`, lấy `iostat -xz 1 5` và đối chiếu EBS/EC2 metrics cùng thời gian; đây là **bước đề xuất cho lần tái phát**, chưa có bằng chứng iostat đã thu trong ca này. Không cài công cụ rồi làm chậm thêm node đang quá tải nếu chưa cân nhắc.

Nếu `k top nodes` báo Metrics API not available, nó không có nghĩa CPU/RAM bằng 0 hay node hết RAM. Trên control plane kiểm metrics-server và APIService; nếu kubelet TLS timeout thì quay lại node/transport/cert evidence:

~~~bash
k get apiservice v1beta1.metrics.k8s.io
k -n kube-system get pods -l k8s-app=metrics-server -o wide
k -n kube-system logs deployment/metrics-server --tail=60
k -n argocd get pods -o wide
k -n argocd get endpointslices \
  -l kubernetes.io/service-name=argocd-repo-server -o wide
k -n argocd get application platform-alloy-dev \
  -o jsonpath='pending={.operation.info}{"\n"}current={.status.operationState.operation.info}{"\n"}phase={.status.operationState.phase}{"\n"}conditions={.status.conditions}{"\n"}reconciled={.status.reconciledAt}{"\n"}'
~~~

Serving certificate thiếu ở [hồ sơ 05](05-kubelet-serving-certificate-thieu.md) và TLS handshake timeout trong sự cố pressure là hai tình huống khác nhau. Không approve CSR hàng loạt hoặc bật insecure chỉ vì có chữ TLS.

### Điều kiện trước khi di chuyển thành phần Argo CD

Giữ node lỗi cordon; kiểm capacity, node selectors/affinity, taints, volumes và PDB của node nhận. Cordon chỉ chặn Pod thường mới, không evict Pod cũ và không chặn mọi DaemonSet. Không dùng drain/force delete như phím tắt khi chưa đánh giá dữ liệu và controller.

Deployment dùng RollingUpdate có thể restart từng cái, chờ Ready rồi mới sang dependency tiếp theo. StatefulSet controller phải xác nhận node cũ đã phản hồi và Pod cũ được dừng graceful trước khi tạo lại; không force-delete để tạo hai tiến trình cùng identity. Nếu Pod đang Terminating trên node mất liên lạc, dừng quy trình và xác minh fencing trước, không lặp delete cưỡng bức.

Không đưa một lệnh “restart toàn bộ argocd” vào runbook. Trong lần thật đã khôi phục repo-server, sau đó Redis/server/controller, rồi kiểm lại sync. Các node/PVC/PDB có thể khác ở lần tới nên lựa chọn thành phần phải theo evidence mới.

## Bản sửa trong repo infra và giới hạn

[Infra PR #13](https://github.com/Vinh5905/blog-infra/pull/13) merge `73b618e5d91df30809f65449cdabdee2d3da7746`. File sở hữu cấu hình là `ansible/files/argocd-values.yml` ở repo **blog-infra**, không nằm trong Application Alloy.

| Container | CPU request | Memory request | Memory limit |
| --- | --- | --- | --- |
| application-controller | 250m | 512Mi | 1Gi |
| repo-server | 100m | 256Mi | 768Mi |
| CMP sidecar | 50m | 128Mi | 256Mi |
| server | 100m | 128Mi | 384Mi |
| Redis | 50m | 64Mi | 256Mi |
| Dex | 25m | 64Mi | 128Mi |
| ApplicationSet | 50m | 64Mi | 256Mi |
| Notifications | 25m | 32Mi | 128Mi |

Requests cung cấp tín hiệu cho scheduling; memory limit đặt giới hạn container, không làm máy có thêm RAM. Tổng limits lớn hơn node RAM không phải usage hiện tại, nhưng overcommit cần theo dõi. Baseline hiện tại không phải giá trị tối ưu được chứng minh bằng load test.

Topology spread dùng `kubernetes.io/hostname`, `maxSkew: 1`, `ScheduleAnyway`, chọn nhãn chung `app.kubernetes.io/part-of=argocd`. Đó là ưu tiên mềm theo phân bố Pod, không phải chống dồn tuyệt đối, không đo cân bằng RAM và không tự di chuyển Pod cũ. Bảy Pod mới đều ở 1b sau upgrade không chứng minh constraint bị lỗi; còn phải xem node đủ điều kiện và thời điểm scheduling. Cũng chưa có nhiều replica của từng thành phần để gọi là Argo CD HA.

Đối chiếu live thay vì chỉ tin Helm render, trên control plane:

~~~bash
k -n argocd get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .spec.containers[*]}{"  "}{.name}{" resources="}{.resources}{"\n"}{end}{end}'
k -n argocd get deployment argocd-repo-server \
  -o jsonpath='{.spec.template.spec.topologySpreadConstraints}{"\n"}'
k -n argocd get statefulset argocd-application-controller \
  -o jsonpath='{.spec.template.spec.topologySpreadConstraints}{"\n"}'
~~~

Trong phiên đã có chart render đúng và bảy Pod Ready/0 restart sau áp dụng playbook 50, nhưng chưa có full live field dump cho cả tám container. Các lệnh trên là bước tái kiểm bổ sung, không phải kết quả mới do viết tài liệu.

## Lỗi tiếp theo sau recovery không phải cùng một nguyên nhân

Backend init lặp lỗi alias dù node Ready: [hồ sơ 41](41-rds-truststore-init-restart-alias.md). Post/UserAuth preview chờ image và quá progress deadline: [hồ sơ 14](14-image-pull-cham-postservice-init.md). Sau khi xử lý riêng các lớp, năm Rollout Healthy, Application Synced/Healthy và smoke HTTPS PASS; không gọi việc đó là bằng chứng đã sửa gốc I/O pressure.

## Cách kể phỏng vấn cập nhật 11/12 trong 90 giây

> Argo CD lỗi render Alloy vì không gọi được repo-server, trong khi worker 1a mất heartbeat và các đường lấy log/metrics cũng timeout. Em kiểm từ Service endpoint xuống Pod rồi xuống node. Số liệu trước recovery có load gần 30 trên 2 vCPU, nhiều task block, I/O wait cao và RAM available thấp. Em chưa kết luận OOM vì exit 143 và kernel query không chứng minh điều đó. Em cordon, khôi phục worker có kiểm soát và chuyển dependency sang node còn đủ điều kiện. Repo-server Ready vẫn chưa đủ: controller, Redis và server còn bị ảnh hưởng, nên em khôi phục tiếp chuỗi đó rồi kiểm operation thực sự sync và OTLP ports được tạo. Sau đó em lưu requests/limits và topology spread mềm vào infra, deploy và mở scheduling lại khi node ổn. Em phân biệt phục hồi đã thành công với nguyên nhân process/device gây nghẽn vẫn chưa xác định.

**Nếu người phỏng vấn hỏi cần làm tiếp gì:** thu process/I/O latency cùng timestamp trước reboot, đối chiếu EBS/EC2 và node metrics, kiểm lại live resource fields, theo dõi tái phát và làm capacity/load test. Không bịa MTTR, nguyên nhân kernel hoặc mức HA chưa đo.

## Bằng chứng / nơi đối chiếu

### Bài vấn đáp tại bảng — hai đường lỗi có gì chung?

~~~text
application-controller → Service repo-server:8081 → Pod repo-server → render
kubectl logs → API server → kubelet:10250 trên worker → log container
~~~

Hai đường đi khác nhau. Tại thời điểm xảy ra lỗi, repo-server và nhiều thành phần Argo CD cùng nằm trên worker mất heartbeat. Điều đó làm giả thuyết sự cố ở worker đáng kiểm tra trước khi sửa chart. Chưa đủ dữ kiện để kết luận chính xác process hay thiết bị nào làm worker nghẽn.

| Quan sát | Quyết định tiếp theo | Điều có thể khiến em đổi hướng |
|---|---|---|
| Connection refused tới 8081 | So ClusterIP, EndpointSlice ready, IP pod và node cùng thời điểm | Endpoint ổn nhưng lỗi chỉ xuất hiện từ một node thì kiểm tra đường Service từ node đó |
| TLS handshake timeout tới 10250 | Kiểm tra Lease, Ready và thử lấy log pod khác cùng node | Nếu Lease vẫn tăng và chỉ một đường mạng lỗi, kiểm tra đường API server tới kubelet |
| Repo-server mới 2/2 nhưng sync còn đứng | Kiểm tra controller, Redis và thời điểm operation | Nếu operation mới báo lỗi template cụ thể, chuyển sang điều tra manifest |
| Argo CD Healthy sau phục hồi | Đối chiếu cổng thật trên Service Alloy | Nếu chỉ thấy 12345, chưa xác nhận thay đổi OTLP đã có hiệu lực |

~~~sh
node=ip-10-10-10-31.ap-southeast-1.compute.internal  # thay bằng node đang gặp lỗi
k -n kube-node-lease get lease "$node" -o custom-columns=RENEW:.spec.renewTime
sleep 15
k -n kube-node-lease get lease "$node" -o custom-columns=RENEW:.spec.renewTime
k -n argocd get pods -o wide
k -n argocd get endpointslices -l kubernetes.io/service-name=argocd-repo-server -o yaml
k -n argocd get application platform-alloy-dev -o 'custom-columns=LAST:.status.reconciledAt,START:.status.operationState.startedAt,END:.status.operationState.finishedAt,PHASE:.status.operationState.phase'
k -n monitoring get svc monitoring-alloy -o 'custom-columns=PORTS:.spec.ports[*].port'
~~~

**Nếu chỉ đủ thời gian lấy một ảnh trước reboot?** Ghi giờ UTC, node, Lease và trạng thái pod. Nếu vẫn vào được máy, lấy thêm vmstat, PSI và kernel log ngay lúc lỗi. Hai mẫu Lease là tín hiệu để kiểm tiếp, chưa đủ tự quyết định reboot. Sau phục hồi, Service đã có 12345, 4317 và 4318. Smoke trace truy vấn được từ Tempo mới xác nhận thêm đường dữ liệu.

Output người vận hành 04/12/2026: NodeStatusUnknown, repo-server probes/restarts, EC2 checks, số liệu sau boot và Tempo Ready; xem thêm file 13.

[Quay lại danh mục](README.md)
