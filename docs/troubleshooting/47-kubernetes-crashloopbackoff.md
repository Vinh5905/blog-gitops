# 47. CrashLoopBackOff trong BlogApp — cùng triệu chứng, hai cách xử lý

**Câu đầu tiên khi debug:** container nào vừa thoát, thuộc revision nào, và lần chạy trước kết thúc vì lý do gì?

| Dấu hiệu quyết định | [Ca 1 · RDS truststore](41-rds-truststore-init-restart-alias.md) | [Ca 2 · MySQL và Blue-Green](43-mysql-connection-budget-bluegreen.md) |
|---|---|---|
| Giai đoạn | Chuẩn bị CA trước khi chạy app | Spring Boot khởi tạo kết nối JDBC |
| Container cần đọc | `rds-truststore` trong init | `app` trong containers |
| Bằng chứng mạnh nhất | `alias <rds-ca-1> already exists` | `Too many connections` |
| Phạm vi sửa | Script tạo store của backend và migration | Ngân sách kết nối chung của ba backend |
| Cách chứng minh | Chạy hai lượt trên cùng thư mục, kiểm tra store | Đo session, pool từng màu, smoke đúng revision |
| Điều dễ làm sai | Xóa Pod làm mất trạng thái cần tái hiện | Thêm replica làm tăng số pool |

Các số liệu bên dưới là bằng chứng lịch sử ngày 11–12/12/2026. Lệnh để dùng khi tái diễn. Không cần gây lại sự cố trên dev để luyện vấn đáp.

## 1. Giải thích trong 30 giây

> Khi một container liên tục thoát và chính sách yêu cầu khởi động lại, kubelet giãn khoảng chờ giữa các lần thử. Trong khoảng chờ đó em có thể thấy CrashLoopBackOff. Em ghi lại Pod UID, hash của Rollout, tên container, lần kết thúc gần nhất và log trước khi tác động. Trong BlogApp, một lần init lỗi vì dữ liệu còn trong volume, lần khác app không lấy được kết nối MySQL. Cùng dòng trạng thái nhưng phải sửa ở hai lớp khác nhau.

### Đọc đúng các trường

- Cột STATUS của kubectl tổng hợp thông tin để người vận hành đọc. Pod phase có thể là Running trong khi một container đang chờ restart. Với init thông thường, có thể thấy `Init:CrashLoopBackOff` và phase Pending.
- `state.waiting.reason` cho biết lý do đang chờ. `lastState.terminated` ghi lại lần kết thúc trước, gồm reason, exitCode, signal và finishedAt nếu có. Khi container đã chạy lại, trường waiting có thể trống.
- `restartCount` thuộc từng container trong Pod. Một Pod thay thế có UID mới và bộ đếm mới. Đừng dùng số 0 trên Pod mới để phủ nhận lịch sử sự cố.
- Mặc định thường gặp là chờ khoảng 10, 20, 40, 80, 160 giây rồi tối đa 300 giây. Sau khoảng 10 phút chạy ổn định, kubelet đặt lại backoff. Cấu hình kubelet và feature gate có thể thay đổi các mốc này. Không suy ra thời gian gián đoạn bằng cách nhân restart count với 300.
- Với Pod ứng dụng có restartPolicy Always, tiến trình chính thoát mã 0 liên tục cũng có thể dẫn tới vòng lặp. Với Job chạy một lần, exit 0 có thể là kết quả mong muốn.

Tham khảo [vòng đời Pod và restart policy](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

## 2. Quy trình điều tra trong 5 phút đầu

Các lệnh dùng shell trên control plane dev với hàm `k` gọi kubectl. Đổi sang kubectl nếu đã cấu hình đúng context. Chạy từng khối, đọc kết quả rồi mới sang bước kế tiếp. Log có thể chứa dữ liệu cá nhân hoặc token, cần che trước khi chia sẻ.

### Bước 1 — xác định tác động tới người dùng

~~~sh
ns=blogapp-dev
svc=userauthservice
k -n "$ns" get rollout "$svc" -o 'custom-columns=PHASE:.status.phase,ACTIVE:.status.blueGreen.activeSelector,PREVIEW:.status.blueGreen.previewSelector,MSG:.status.message'
k -n "$ns" get svc "$svc" "$svc-preview" -o 'custom-columns=NAME:.metadata.name,HASH:.spec.selector.rollouts-pod-template-hash'
k -n "$ns" get pods -l "app=$svc" -o wide -L rollouts-pod-template-hash
for service in "$svc" "$svc-preview"; do
  echo "$service"
  k -n "$ns" get endpointslices -l "kubernetes.io/service-name=$service" -o jsonpath='{range .items[*].endpoints[*]}{.targetRef.name}{" ready="}{.conditions.ready}{" terminating="}{.conditions.terminating}{"\n"}{end}'
done
~~~

**Đọc kết quả:** đối chiếu hash → tên pod → endpoint ready. Active còn endpoint khỏe và chỉ preview hỏng thì giữ traffic ở active, dừng promote và thử API trên đúng preview sau khi sửa. Nếu active cũng mất endpoint, ưu tiên khôi phục đường phục vụ và kiểm tra dependency chung. Khi hai Service cùng hash, không có hai bản độc lập để so sánh.

### Bước 2 — chụp bằng chứng trước khi xóa hay restart

~~~sh
printf 'Nhập tên Pod lỗi từ bảng trên: '
read -r pod
date -u
k -n "$ns" get pod "$pod" -o 'custom-columns=UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,POLICY:.spec.restartPolicy'
for field in initContainerStatuses containerStatuses; do
  echo "$field"
  k -n "$ns" get pod "$pod" -o "jsonpath={range .status.${field}[*]}{.name}{' ready='}{.ready}{' restarts='}{.restartCount}{' wait='}{.state.waiting.reason}{' currentExit='}{.state.terminated.exitCode}{' last='}{.lastState.terminated.reason}{' exit='}{.lastState.terminated.exitCode}{' signal='}{.lastState.terminated.signal}{' finished='}{.lastState.terminated.finishedAt}{'\\n'}{end}"
done
k -n "$ns" describe pod "$pod"
uid=$(k -n "$ns" get pod "$pod" -o jsonpath='{.metadata.uid}')
k -n "$ns" get events --field-selector "involvedObject.uid=$uid" --sort-by=.metadata.creationTimestamp
~~~

Events hữu ích nhất khi đọc theo thứ tự. Tìm `Unhealthy`, `Killing`, `FailedMount` hoặc `Failed` trước dòng BackOff. Event có thể gộp nhiều lần hoặc hết hạn. Đối chiếu giờ finishedAt với log có timestamp.

### Bước 3 — lấy đúng log và kiểm tra phạm vi

~~~sh
container=rds-truststore  # đổi thành app nếu init đã thành công
k -n "$ns" logs "$pod" -c "$container" --previous --timestamps --tail=120
k -n "$ns" logs "$pod" -c "$container" --timestamps --tail=120
k get nodes
k -n "$ns" top pods --containers
~~~

`--previous` lấy lần chạy trước của container đó trong cùng Pod. Nếu không có, kiểm tra log hiện tại, trạng thái terminated, events và dữ liệu tập trung còn lưu. Khi lấy log báo TLS handshake timeout tới 10250, xem [ca worker mất heartbeat](12-worker-notready-reposerver-restart.md). Lỗi đường lấy log chưa giải thích được vì sao JVM thoát.

Trong Grafana Explore → Loki, đặt khung giờ sát sự cố rồi dùng truy vấn sau nếu stream đã được thu thập. Nếu thiếu log init, kiểm tra bộ lọc Alloy và thời gian lưu.

~~~logql
{namespace="blogapp-dev", pod=~"(userauthservice|commentservice|postservice)-.+"}
  |~ "already exists|Too many connections|SQLNonTransientConnectionException"
~~~

## 3. Đọc dấu hiệu và chọn phép kiểm tra

| Quan sát | Kiểm tra kế tiếp | Cạm bẫy |
|---|---|---|
| Init:0/1 | Events, Pod IP, image pull, volume, trạng thái init | Có thể vẫn đang chuẩn bị, chưa chắc đã crash |
| ImagePullBackOff | Tên image, tag hoặc digest, quyền registry, kết nối | App có thể chưa từng chạy |
| CreateContainerConfigError | Tên Secret, ConfigMap và key trong spec so với events | Không in toàn bộ giá trị Secret |
| Exit 1, Error | Dòng lỗi cụ thể trước khi thoát và lệnh entrypoint | Mã 1 quá chung để kết luận |
| Exit 137 | Kiểm tra OOMKilled, memory limit, lịch sử memory và kernel | 137 thường ứng với SIGKILL, cũng có thể do hết thời gian graceful shutdown |
| Exit 143 | Tìm SIGTERM, rollout, eviction và sự kiện probe | Chưa đủ chứng minh OOM hay app lỗi |
| Ready 0/1, restart không tăng | Kiểm tra readiness và endpoint | App có thể vẫn chạy |
| Rollout Degraded | Đọc message, abort, AnalysisRun và trạng thái container | Analysis thất bại cũng có thể làm Rollout Degraded |

### Nếu bị hỏi về probe

Trong [template backend](../../charts/blogapp/templates/backend-rollouts.yaml), startup gọi `/actuator/health/liveness` trên cổng management mỗi 5 giây, failureThreshold 36. Ngân sách danh nghĩa khoảng **180 giây**. Khi startup thành công, liveness kiểm tra mỗi 10 giây, readiness mỗi 5 giây.

- Startup hoặc liveness thất bại tới ngưỡng có thể khiến kubelet dừng container để khởi động lại. Tìm chuỗi Unhealthy → Killing và thời điểm tương ứng.
- Readiness thất bại làm Pod mất trạng thái sẵn sàng, thường bị loại khỏi tập endpoint phục vụ. Riêng readiness không yêu cầu restart.
- Nếu keytool thoát trong init hoặc JVM tự thoát vì JDBC trước ngưỡng, tăng thời gian probe không giải quyết nguyên nhân. Ba phút này cũng độc lập với scaleDownDelaySeconds của Blue-Green.

Tham khảo [cơ chế probe của Kubernetes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/).

## 4. Ca thực tế A — init RDS truststore restart 39 lần

### Từ triệu chứng đến giả thuyết

Ngày 11/12, sau khi worker phục hồi, cả ba node Ready nhưng backend cũ vẫn chưa sẵn sàng. Ở Pod `userauthservice-6b65fb64b8-pbq8q`, app từng hiện Unknown. Điểm quyết định nằm ở **init rds-truststore, exit 1, restart 39 lần**. Lệnh đã lấy được bằng chứng trong phiên đó là `k -n blogapp-dev logs userauthservice-6b65fb64b8-pbq8q -c rds-truststore --previous --tail=60`.

~~~text
keytool error: java.lang.Exception: Certificate not imported, alias <rds-ca-1> already exists
~~~

| Giả thuyết | Bằng chứng để giữ hoặc loại |
|---|---|
| Worker vẫn mất liên lạc | Node đã Ready và đọc được lỗi ứng dụng cụ thể. Tiếp tục điều tra script trong Pod này. |
| CA hết hạn hoặc sai hostname | Thông báo trùng alias xảy ra ở thao tác import nội bộ. Chưa có lỗi TLS handshake để kết luận về RDS. |
| Script tạo trùng alias ngay lượt đầu | Thử với store sạch và cùng CA. Lượt đầu thành công, lần hai dùng lại thư mục mới thất bại. |
| Store sinh ở lượt trước còn tồn tại | Khớp cả log, vòng đời volume và phép thử hai lượt. Đây là nguyên nhân đã tái hiện. |

### Vẽ cơ chế khi vấn đáp

~~~text
CA nguồn chỉ đọc → init tách PEM → keytool import → emptyDir/truststore.p12 → app đọc
                                          ↑
Lượt init kế tiếp trong cùng Pod → alias rds-ca-1 đã có → exit 1 → kubelet chờ
~~~

`emptyDir` tồn tại theo Pod và giữ dữ liệu giữa các lần container chạy lại. Init thông thường đã hoàn tất không chạy lại sau mỗi lần app restart. Tuy nhiên khi init phải thực thi lại, đầu ra cũ có thể còn đó. Không có đủ dữ kiện để quy mọi lần chạy lại cho một nguyên nhân ở worker. Xem [init containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) và [emptyDir](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir).

### Bản sửa và cách chứng minh

Đối chiếu [backend-rollouts.yaml](../../charts/blogapp/templates/backend-rollouts.yaml) và [migration-jobs.yaml](../../charts/blogapp/templates/migration-jobs.yaml). Đoạn trích sau thuộc script init trong container, **không chạy trên máy quản trị**.

~~~sh
cd /var/run/blogapp-rds
rm -f -- truststore.p12 rds-ca-*.pem
~~~

Thư mục đích dành cho file sinh ra. Sau khi dọn, script tách lại PEM từ nguồn chỉ đọc rồi dựng lại PKCS12. Cách này phù hợp vì init sở hữu đầu ra và app chỉ bắt đầu khi init thành công. Nếu store còn chứa khóa do bên khác quản lý thì phải thiết kế cách cập nhật riêng.

1. **Trước sửa:** giữ cùng thư mục qua hai lượt, dùng cùng CA. Lượt thứ hai tái hiện duplicate alias.
2. **Sau sửa:** kiểm thử Docker với UID 999 và 10001, chạy lặp và kiểm đủ ba certificate. Idempotent ở đây nghĩa là nội dung tin cậy đúng sau mỗi lượt, không yêu cầu hai file PKCS12 giống từng byte.
3. **Phạm vi:** kiểm tra manifest của ba backend và ba migration. Helm lint riêng lẻ không thực thi keytool.
4. **Trên dev:** ba migration hoàn tất, preview và smoke qua gateway đạt. Không chủ động gây lại lỗi init trên cluster đang phục vụ. Các Job từng có DeadlineExceeded cần bằng chứng riêng trước khi gán cùng nguyên nhân.

**Nếu người phỏng vấn đề xuất xóa Pod:** Pod mới có thể có store sạch nên tạm phục hồi. Chỉ làm sau khi lưu log, kiểm tra controller quản lý Pod và đánh giá ảnh hưởng tới endpoint. Bản sửa lâu dài phải vượt qua lần import thứ hai. Thêm `|| true` sẽ che cả lỗi quyền ghi hoặc CA hỏng.

## 5. Ca thực tế B — ứng dụng hết kết nối MySQL khi chạy hai màu

### Vì sao RDS available mà UserAuth preview vẫn crash?

Ngày 12/12, hai phiên bản backend cùng tồn tại. UserAuth preview gặp CrashLoopBackOff. Ở giai đoạn sau, log lần chạy trước của Comment cũng cho thấy lỗi kết nối. Hibernate báo không xác định được dialect vì thiếu JDBC metadata. Dòng giải thích trực tiếp hơn nằm trong chuỗi exception.

~~~text
java.sql.SQLNonTransientConnectionException: Too many connections
~~~

~~~text
Blue còn giữ pool + Green mở pool mới
  → MySQL từ chối kết nối mới
  → Hibernate không đọc được metadata qua JDBC
  → quá trình khởi tạo ứng dụng thất bại
  → container thoát và kubelet thử lại
~~~

Không gán exit code hay số lần restart của ca A cho ca B. Trong ca này, cần đọc log `-c app --previous`. Việc đổi Hibernate dialect không cấp thêm kết nối. RDS available cho biết trạng thái dịch vụ, chưa xác nhận còn chỗ cho session mới.

### Chứng minh bằng số liệu

RDS MySQL dev dùng chung một instance cho ba backend. Truy vấn cho thấy max_connections bằng 60. CloudWatch DatabaseConnections từng lên khoảng 58. Mẫu session cho thấy Post khoảng 20, Comment 20, UserAuth 10. Những mẫu này không chụp cùng thời điểm. Không phân bổ phần chênh lệch cho một client cụ thể khi thiếu chứng cứ.

| Thời điểm | Trần kết nối của ba pool ứng dụng theo số Pod | Phần còn lại trước client khác |
|---|---:|---:|
| Chỉ Blue, mỗi service một pod | 3 × 10 = 30 | 30 |
| Blue và Green dùng cấu hình cũ | 3 × (10 + 10) = 60 | 0 |
| Blue cũ, Green mới | 3 × (10 + 5) = 45 | 15 |
| Cả hai màu đã dùng cấu hình mới | 3 × (5 + 5) = 30 | 30 |

Đây là **trần lý thuyết**, chưa tính quản trị, migration, pod đang kết thúc và client khác. Một pool max 5, minimumIdle 1 không có nghĩa lúc nào cũng mở đúng một kết nối. Cũng không thể coi mọi session Sleep là rò rỉ.

### Kiểm tra không làm thay đổi DB

Trong phiên MySQL đã xác thực qua đường kết nối được phép, chỉ lấy số liệu tổng hợp. Tài khoản hạn chế quyền có thể chỉ thấy một phần session.

~~~sql
SELECT UTC_TIMESTAMP(), @@GLOBAL.max_connections;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SELECT USER, DB, COMMAND, COUNT(*) AS sessions
FROM information_schema.PROCESSLIST
GROUP BY USER, DB, COMMAND
ORDER BY sessions DESC;
~~~

Trong Prometheus, dùng cửa sổ bao trùm cả lúc có hai màu. Giữ nhãn pod rồi đối chiếu hash với Service ở bước 1.

~~~promql
max by (application, pod) (hikaricp_connections_max{namespace="blogapp-dev"})
~~~

~~~promql
max by (application, pod) (
  max_over_time(hikaricp_connections_pending{namespace="blogapp-dev"}[5m])
)
~~~

- Pending tăng ở một pod khi DB còn nhiều chỗ → kiểm tra truy vấn chậm, transaction dài và thời gian giữ kết nối.
- Nhiều service bị MySQL từ chối → kiểm tra tổng session toàn instance. App chết trước khi mở endpoint metrics có thể thiếu hẳn series.
- Pending bằng 0 chỉ mô tả các lần lấy mẫu. Một đợt chờ ngắn giữa hai lần scrape có thể bị bỏ sót.

### Phục hồi theo thứ tự nào?

1. **Giữ đường phục vụ.** Kiểm tra active từng service trước khi thu hồi preview. Với Comment, active từng phải tạo lại trên worker khác. Không abort hàng loạt khi chưa biết endpoint nào còn hoạt động.
2. **Phân biệt hai sự cố đồng thời.** Có lúc yêu cầu abort UserAuth đã gửi nhưng ReplicaSet chưa giảm. Hai Rollouts controller cùng nằm trên worker mất heartbeat. Sau khi chuyển controller và xác nhận leader lease tiếp tục renew, preview về 0. Việc controller chậm xử lý và lỗi JDBC cần hai luồng điều tra riêng.
3. **Xác minh tài nguyên đã trả.** ReplicaSet 0/0/0 chưa chứng minh kết nối DB đã đóng nếu pod cũ còn Terminating trên node mất liên lạc. Đối chiếu session và CloudWatch. Mức 30–31 sau chuỗi abort và reboot xảy ra trước khi cấu hình pool mới được triển khai.
4. **Sửa qua GitOps.** [PR #30](https://github.com/Vinh5905/blog-gitops/pull/30) đưa maximumPoolSize về 5 và minimumIdle về 1. Kiểm tra cấu hình thực tế trên ba backend, migration, smoke preview, promote tuần tự rồi smoke HTTPS. Năm Rollout Healthy.
5. **Đo đánh đổi.** Bài k6 đọc 3 VU trong 3 phút sau đó đạt 1.425/1.425 check, 0/1.427 request lỗi, p95 tổng 60,32 ms. Đây là mốc tải nhẹ. Khi cần chứng minh pool đủ dùng ở tải cao hơn, đo thêm thời gian lấy connection, timeout, pending và p95 theo endpoint trong lúc cả hai màu cùng chạy.

**Vì sao không scale thêm worker?** Worker mới bổ sung chỗ chạy Pod. MySQL vẫn có giới hạn riêng. Nếu tăng replica của backend dùng JDBC, tổng số pool có thể còn tăng. HPA Gateway trong đồ án có thể tăng lưu lượng xuống backend nhưng không trực tiếp thêm pool cho ba service này.

## 6. Tiêu chí khép lại sự cố

~~~sh
k -n "$ns" get jobs
k -n "$ns" get rollouts.argoproj.io -o 'custom-columns=NAME:.metadata.name,PHASE:.status.phase,READY:.status.readyReplicas,ACTIVE:.status.blueGreen.activeSelector,PREVIEW:.status.blueGreen.previewSelector'
k -n "$ns" get pods -l "app=$svc" -o wide
k -n argocd get application blogapp-dev
~~~

- [ ] Đúng Pod và revision đã qua init, app Ready. Theo dõi restart count qua nhiều lần lấy mẫu trên cùng UID.
- [ ] Không còn lỗi gốc mới cùng thời điểm. Nếu Job đã bị dọn, tìm kết quả trong lịch sử sync thay vì suy đoán.
- [ ] Preview có endpoint sẵn sàng, AnalysisRun đạt nếu revision có gate. Smoke đúng Green trước khi promote. BlueGreenPause có thể là bước chờ phê duyệt hợp lệ.
- [ ] Sau promote, Service trỏ đúng revision, replica cũ được thu hồi theo cấu hình, Argo CD Synced và Healthy.
- [ ] Kiểm tra luồng nghiệp vụ qua HTTPS. Với ca B, xác minh cả session DB khi hai màu chồng lấn và sau khi thu hồi.

## 7. Luyện vấn đáp

### Nếu chỉ được kể một phút

> Em gặp CrashLoopBackOff ở hai tầng. Lần đầu trên UserAuth, em thấy init restart 39 lần. Log lần trước báo keytool gặp alias có sẵn. Em tái hiện bằng cách chạy hai lượt trên cùng thư mục và sửa script để dựng lại truststore từ CA nguồn. Lần sau ứng dụng đã vào Spring Boot nhưng JDBC báo Too many connections. Ba backend chạy hai màu, mỗi pool tối đa 10, cộng lại bằng giới hạn 60 của MySQL. Nhóm em kiểm tra active trước khi thu hồi preview và hạ pool xuống 5, idle tối thiểu 1. Sau đó kiểm tra đúng preview và smoke HTTPS. Điều em rút ra là cần xác định đúng container, revision và tài nguyên dùng chung trước khi quyết định restart hay scale.

### Câu hỏi phản biện

| Câu hỏi | Ý chính cần trả lời |
|---|---|
| Tại sao em xem log lần trước trước tiên? | Lần vừa chết thường chứa exception đầy đủ. Lần mới có thể chưa in gì hoặc đang chờ. Nếu chưa có lần trước, đọc log hiện tại và events. |
| Em chứng minh lỗi init có tính lặp lại bằng gì? | Cùng nguồn CA, UID và thư mục đích qua hai lượt. Thử trên thư mục mới mỗi lượt sẽ bỏ sót điều kiện gây lỗi. |
| Exit 1 có đồng nghĩa lỗi Java không? | Đây là mã thoát chung. Ca A là keytool trong init, chưa đến tiến trình app của lượt đó. |
| Tăng giới hạn DB lên 120 có được không? | Cần đo RAM, tải truy vấn và số session đồng thời trước. Trong ca này thay đổi nhỏ hơn là kiểm soát tổng pool theo số replica. |
| Cache có ngăn sự cố tái diễn không? | Cache có thể giảm truy vấn đọc. Pool vẫn có thể mở kết nối lúc khởi động ngay cả khi ít request. |
| Tại sao HTTP 200 nhưng em vẫn chặn promote? | Request có thể chỉ đi qua Blue. Cần chứng minh đúng hash Green, endpoint và chức năng preview. |
| Em có chứng minh không mất request không? | Chưa. Smoke và k6 xác nhận những khoảng đã đo. Muốn nói về toàn bộ sự cố cần chuỗi đo liên tục qua thời điểm chuyển traffic. |

### Bài tự kiểm không nhìn đáp án

1. Che hai cột ca thực tế ở đầu bài. Với mỗi log, nói tên container, một giả thuyết cạnh tranh và phép thử có thể bác bỏ kết luận của mình.
2. Nếu ba backend mỗi bên có hai active và một preview, tất cả pool max 5, trần là bao nhiêu? **3 × (2 + 1) × 5 = 45.** Hãy giải thích vì sao 15 chỗ còn lại chưa chắc đủ.
3. Nếu init đã Completed, app chưa Ready nhưng restart count đứng yên, bước tiếp theo là gì? Đọc readiness, logs và endpoint trước khi gọi đây là vòng lặp crash.

[Ôn phỏng vấn](PHONG-VAN.md) · [Danh mục troubleshooting](README.md)
