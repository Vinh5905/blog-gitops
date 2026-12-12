# MySQL hết kết nối khi blue và green cùng chạy

Cập nhật 12/12/2026, giờ Việt Nam. PR #30 đã merge tại 8145fa91c83315a9348568e5a074ee5a78512a40; đã xác nhận pool 5/1 thực tế trên ba backend bằng env và metrics Hikari. Smoke backend preview, gateway preview và HTTPS sau promote đều được người vận hành xác nhận PASS. Năm Rollout Healthy, Application Synced/Healthy, bốn blue backend/gateway đã về 0. Đây là nghiệm thu chức năng ở tải nhẹ; chưa có benchmark pool hoặc kết luận nguyên nhân gốc worker mất heartbeat.

## Bối cảnh và ảnh hưởng

Dev dùng RDS MySQL db.t4g.micro, ba backend truy cập cùng DB instance qua các database/user riêng. Mỗi backend có một replica active; đợt blue-green đang pause còn thêm một replica preview. Khi bật dev, backend khởi động đồng thời; UserAuth preview CrashLoopBackOff dù RDS đã available và các node đã Ready.

Log gốc có `java.sql.SQLNonTransientConnectionException: Too many connections`. Hibernate tiếp tục báo không xác định được dialect vì không lấy được JDBC metadata; cần xử lý lỗi kết nối gốc trước. Không coi thông báo dialect là bằng chứng thiếu cấu hình dialect.

## Bằng chứng đã kiểm

- RDS parameter group in-sync; CloudWatch DatabaseConnections đạt khoảng 58 trong nhiều phút.
- Truy vấn đọc trực tiếp lúc 00:04:31 ngày 12/12/2026: `@@max_connections=60`, `@@wait_timeout=28800`.
- Danh sách session chỉ lấy ID/user/host/database/command/time và trạng thái transaction, không lấy query text: Post khoảng 20, Comment khoảng 20, UserAuth khoảng 10 kết nối. Không thấy session từ worker 10.10.11.202 đã reboot để có căn cứ dọn session treo.
- SSM 2fa74d34-60f9-474b-8a69-ed3ad43ef1f4: active backend Ready, riêng UserAuth preview 0/1. SSM a320c374-40e5-4bd6-8d49-4a33856c5c6d: bốn job Java có ít nhất một target up=1, web GET 200, monitoring readiness 200; các kiểm tra này không chứng minh preview đã đạt smoke test.
- Truy vấn DB dùng tunnel SSM qua automation và TLS kiểm chứng CA/hostname RDS. Tunnel đã đóng; không đưa credentials vào source, SSM command hoặc output. Không KILL session hoặc tăng max_connections.

## Nguyên nhân và ngân sách kết nối

### Bài tính tại bảng cho người phỏng vấn

Cộng riêng từng nhóm pod còn giữ pool. Với mỗi nhóm, lấy số pod nhân maximumPoolSize. So tổng này cộng phần dành cho migration, quản trị và client khác với giới hạn instance.

| Tình huống | Phép tính | Trần pool app | Phần còn lại trên 60 trước client khác |
|---|---|---:|---:|
| Chỉ active, cấu hình cũ | 3 × 10 | 30 | 30 |
| Hai màu cùng cấu hình cũ | 3 × (10 + 10) | 60 | 0 |
| Chuyển đổi lần đầu | 3 × (10 + 5) | 45 | 15 |
| Hai màu đã sửa | 3 × (5 + 5) | 30 | 30 |
| Giả sử cả ba backend đều chạy 2 active và 2 preview | 3 × (2 + 2) × 5 | 60 | 0 |

Dòng cuối là bài toán giả định. HPA hiện áp dụng cho Gateway. Gateway tăng replica có thể tăng lưu lượng xuống backend nhưng không tự nhân số pool của ba backend. Khi promote cần tính cả pod cũ trong thời gian chờ scale-down và kiểm tra session thực tế nếu pod còn Terminating.

**Tại sao thấy 58 mà vẫn báo hết 60?** CloudWatch, lần lấy session và log JDBC có thời điểm, độ phân giải và phạm vi đếm khác nhau. Giá trị 58 cho thấy gần trần. Bằng chứng bị từ chối là lỗi JDBC. Không đủ dữ liệu để gán chính xác hai kết nối còn lại cho một tiến trình.

### Phân biệt pool cục bộ với giới hạn toàn DB

Trong Grafana Explore, chọn Prometheus và đặt khoảng thời gian trùm cả trước và sau rollout. Chạy từng truy vấn riêng, giữ nhãn pod để thấy chênh lệch hai màu.

~~~promql
max by (application, pod) (max_over_time(hikaricp_connections_pending{namespace="blogapp-dev"}[5m]))
~~~

~~~promql
100 * hikaricp_connections_active{namespace="blogapp-dev"}
  / hikaricp_connections_max{namespace="blogapp-dev"}
~~~

- Pending tăng cùng active sát max trên một pod trong khi DB còn dư kết nối → kiểm tra thời gian giữ connection, truy vấn chậm và transaction trước khi tăng pool.
- Nhiều service cùng báo Too many connections → kiểm tra toàn instance, kể cả session idle. Pod chết khi khởi động có thể chưa xuất metrics.
- Thiếu series → kiểm tra scrape và label trước. Pending bằng 0 tại các lần scrape vẫn có thể bỏ sót đợt chờ ngắn.

Trong phiên MySQL đã xác thực, chạy truy vấn chỉ đọc sau. Quyền của tài khoản có thể giới hạn danh sách session nhìn thấy.

~~~sql
SELECT UTC_TIMESTAMP(), @@GLOBAL.max_connections;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SELECT USER, DB, COMMAND, COUNT(*) AS sessions, MAX(TIME) AS longest_state_seconds
FROM information_schema.PROCESSLIST
GROUP BY USER, DB, COMMAND
ORDER BY sessions DESC;
~~~

**Đánh đổi khi giảm pool.** Nếu chờ lấy connection tăng và p95 tăng cùng lúc, cần xem thêm thời gian thực thi SQL. Tăng pool khi DB đã bão hòa có thể khiến tình hình xấu hơn. Cache chỉ giúp giảm một số truy vấn đọc, không giải quyết trực tiếp việc nhiều pool khởi tạo đồng thời.

HikariCP mặc định maximumPoolSize=10; khi không cấu hình minimumIdle, giá trị này bằng maximumPoolSize. Ba service x hai phiên bản x 10 tạo nhu cầu tối đa 60 kết nối, chưa chừa phần quản trị/migration/RDS. Việc mỗi service dùng database riêng không tạo giới hạn kết nối riêng cho DB instance.

Đề xuất cho dev: tối đa 5 kết nối mỗi Pod, minimumIdle=1. Sau khi cả hai phiên bản cùng dùng cấu hình mới, tổng pool ứng dụng tối đa là 3 x 2 x 5 = 30. Trong lần chuyển đầu, blue cũ còn pool 10 và green mới pool 5, tổng tối đa 45; vẫn cần quan sát kết nối ngoài các pool này. Đây là cấu hình khởi đầu theo ngân sách dev, chưa phải kết quả tối ưu bằng load test. HPA tăng replica hoặc thêm service cần tính lại toàn bộ ngân sách.

## Cách triển khai đề xuất

1. Thêm database.pool.maximumPoolSize/minimumIdle vào charts/blogapp/values.yaml; truyền qua SPRING_DATASOURCE_HIKARI_MAXIMUMPOOLSIZE và SPRING_DATASOURCE_HIKARI_MINIMUMIDLE trong env của container app tại backend-rollouts.yaml.
2. Đặt env pool bên ngoài điều kiện tracing.enabled để tắt Java Agent vẫn giữ giới hạn DB. Đặt vào Pod template để thay đổi tạo revision green mới; sửa riêng ConfigMap envFrom không tự cập nhật environment của process đang chạy.
3. Kiểm Helm lint/render cho tracing bật và tắt, đồng thời kiểm giá trị override. Bản đề xuất đã render thành công trong chart tạm: ba backend có pool env đúng, năm Rollout có scaleDownDelaySeconds=180. Chưa sửa code nguồn thay người vận hành trong bước hướng dẫn này.
4. Trước merge, đối chiếu active selector, Service endpoints và readiness, rồi thu hồi các preview cũ bằng abort có kiểm soát. Các Job Flyway là PreSync; nếu MySQL còn bão hòa, migration có thể hết deadline trước khi Rollout mới được áp dụng. Cần kiểm chứng số kết nối giảm trước khi bắt đầu sync mới. Chưa thực hiện abort trong hồ sơ này.
5. Merge/sync, chờ migration hoàn thành, green đúng revision Ready và kiểm pool thực tế. Chạy smoke preview và gateway preview, sau đó mới promote theo thứ tự backend rồi gateway. Sau chuyển traffic, chờ scale-down delay rồi xác nhận ReplicaSet cũ về 0.

Thay đổi pool dùng image digest hiện có, không phụ thuộc việc publish lại image của source CI. Pipeline source request logging đang lỗi ký Sigstore/Rekor là một sự cố khác.

## Kiểm tra sau triển khai

Trong shell control plane có helper k:

```sh
k -n blogapp-dev get rollouts.argoproj.io -o 'custom-columns=NAME:.metadata.name,PHASE:.status.phase,ACTIVE:.status.blueGreen.activeSelector,PREVIEW:.status.blueGreen.previewSelector'
k -n blogapp-dev get pods
k -n blogapp-dev get jobs
```

Đọc env của đúng Pod preview mới, không dùng Pod active cũ để kết luận bản sửa chưa vào:

```sh
# Thay TEN_POD_PREVIEW bằng Pod có hash đúng previewSelector vừa đọc.
k -n blogapp-dev exec TEN_POD_PREVIEW -c app -- printenv SPRING_DATASOURCE_HIKARI_MAXIMUMPOOLSIZE SPRING_DATASOURCE_HIKARI_MINIMUMIDLE
```

Kỳ vọng hai dòng 5 và 1. Kiểm thêm metric pool khi đã scrape để xác nhận ứng dụng thực sự bind cấu hình:

```promql
max by (application, pod) (
  hikaricp_connections_max{namespace="blogapp-dev"}
)
```

Green mới kỳ vọng max=5; active cũ có thể vẫn max=10 trước promote. Theo dõi DatabaseConnections và lỗi getConnection/timeout trong suốt smoke và sau chuyển traffic. Năm Rollout Ready không thay thế kiểm thử nghiệp vụ và đo DB.

## Bản sửa đã sync sau migration PreSync

PR #30 merge lúc 01:11:37 ngày 12/12 (giờ Việt Nam). Người vận hành chụp output ngay khi ba migration Complete nên lúc đó vẫn thấy DELAY=300 và hash cũ; chưa coi đây là lỗi sync. SSM 60ae2183-e03c-49b6-9774-42b9ac10ff0a sau đó xác nhận Application Synced/Suspended, operation Succeeded đúng revision merge 8145fa9, không conditions lỗi; cả năm Rollout đã DELAY=180. Ba preview mới: UserAuth 7cb557458f, Post bdf7bffcc, Comment 5f767456f7, đều Ready và không restart tại lần kiểm tra. Abort cũ đã được controller bỏ khi nhận Pod template mới; backend Paused để chờ nghiệm thu/promote.

SSM e343c3fd-ae09-4b16-987d-e0e6a34af31e Success: printenv đúng hai biến Hikari cho từng Pod preview trả 5/1; truy vấn hikaricp_connections_max/min từ Prometheus theo đúng Pod mới cũng lần lượt 5/1. Đây là bằng chứng Spring đã bind cấu hình, mạnh hơn việc chỉ đọc manifest hoặc env. Chưa coi active cũ phải có max=5 trước khi promote.

Chuẩn bị smoke trực tiếp backend preview từ scripts/smoke-test.sh của source commit 8594d626cb42aca56ea7d5a6f04e528e0fa86bdf. Chỉ đổi các URL /api/auth, /api/post, /api/comment sang Service preview đúng selector và đổi thông báo kết quả để không nhận nhầm là same-origin/HTTPS. Thêm connect/max timeout cho curl, không tự retry các POST. Bản biến đổi đã qua bash -n trong thư mục tạm local; chưa thực thi smoke request thay người vận hành. Bài kiểm tạo hai tài khoản tổng hợp; bài viết và bình luận được dọn khi thành công, tài khoản test vẫn tồn tại.

Người vận hành đã chạy bản smoke trực tiếp ba backend preview và báo PASS toàn bộ signup/login hai user, tạo/đọc bài viết và bình luận, malformed JWT=401, ownership sai=403 và dọn bài/bình luận test. Username đầu là smoke1797013106. Đây không phải bài test qua gateway preview hoặc HTTPS cùng origin. SSM cd6d0f97-84f0-49ef-acb5-c5e95c2a5f66 sau smoke xác nhận ba hash preview không đổi: UserAuth 7cb557458f, Post bdf7bffcc, Comment 5f767456f7; Service preview trỏ đúng, Pod Ready trên node Ready, delay=180 và pause reason BlueGreenPause. Chưa patch promote thay người vận hành. Bước tiếp theo là promote đúng ba hash đã kiểm, xác nhận active Service đổi selector, rồi smoke gateway preview trước khi promote gateway.

Người vận hành đã promote ba backend và gửi trạng thái Healthy với active=preview đúng ba hash mới. SSM 9ca246cb-6cad-441c-b4e9-98db024dee56 đối chiếu cả Rollout lẫn active Service đều đúng các hash đã smoke; gateway preview 6669dcb4dd vẫn Ready và Service trỏ đúng. Ba ReplicaSet blue cũ còn desired/current=1 ở lần chụp này, chưa kết luận lỗi hoặc xác nhận cleanup vì cần đối chiếu thời gian sau từng promote.

Chuẩn bị bài gateway preview từ cùng source smoke script đã pin. Chỉ chuyển phép kiểm frontend sang FRONTEND_URL riêng; toàn bộ 13 API request vẫn dùng BLOG_URL trỏ gateway preview, không thay sang URL backend trực tiếp. Bản biến đổi đã qua bash -n tại local; chưa gửi smoke request thay người vận hành. Bài này kiểm routing/JWT/ownership qua gateway, không chứng minh HTTPS cùng origin hoặc hành vi browser.

Người vận hành xác nhận smoke gateway preview PASS. SSM b7cfb2d8-9ae6-43b9-9cc1-914ace8d7e02 kiểm lại gateway active 8f45fd575, preview 6669dcb4dd vẫn Ready/BlueGreenPause và delay=180; bốn node Ready. Ba blue backend UserAuth 557cdf8595, Post 86894b5d7c, Comment 5dbd5bc87f đều desired/current/ready=0/0/0. Đây là bằng chứng đã cleanup blue backend sau promote; ReplicaSet object lịch sử vẫn tồn tại theo revisionHistoryLimit. Chưa xác nhận độ chính xác thời gian đúng từng giây từ lần chuyển traffic, chưa promote gateway tại mốc này.

Người vận hành tiếp tục promote gateway, chờ old ReplicaSet 8f45fd575 về 0 và chờ Pod blue cũ kết thúc; script in PASS. Output cuối xác nhận gateway active 6669dcb4dd, frontend 769985674d, Comment 5f767456f7, Post bdf7bffcc, UserAuth 7cb557458f; cả năm Healthy/Ready1 và Application blogapp-dev Synced/Healthy. Chưa có kết quả smoke HTTPS sau đợt promote này ở thời điểm ghi nhận. Chuẩn bị bài cuối bằng source smoke script cùng commit pin, giữ frontend và cả 13 API request trên https://dev.blogapp.todicode.tech, thêm timeout cho curl và kiểm shell syntax tại local; không thực thi request thay người vận hành. Bài này không thay thế kiểm browser/CORS hoặc load test.

Người vận hành đã xác nhận Smoke HTTPS PASS sau promote. SSM e174ddfc-ec8e-4bc3-9876-a0f6aee1f133 đối chiếu bốn node Ready/không cordon, bốn blue ReplicaSet desired/current=0, Application Synced/Healthy đúng merge 8145fa9. Mẫu top nodes: control plane RAM 67%, worker 1a 62%, hai worker 1b 45%/49%; CPU lần lượt 9%/4%/5%/6%. Đây là ảnh chụp sau nghiệm thu, không phải đo tải kéo dài. CloudWatch DatabaseConnections các phút 01:36 và 01:37 ngày 12/12 có Average/Maximum=3; phù hợp pool idle nhỏ nhưng không dùng số này để suy ra throughput hoặc SLA. Tổng worker vẫn là ba, chưa scale-in về baseline hai worker.

## Gợi ý trả lời phỏng vấn sau khi đã nghiệm thu

Kể theo chuỗi: blue-green làm tăng số pool cùng tồn tại; RDS available vẫn có thể từ chối kết nối khi chạm giới hạn; dùng log SQL gốc và process list để phân biệt bão hòa pool với sai dialect hoặc session treo. Thiết kế lại ngân sách theo tổng service x replica x phiên bản và chừa headroom cho migration/quản trị. Chỉ nhận kết quả đã triển khai và đo được, không biến bản đề xuất này thành kết quả nghiệm thu.

Tham khảo: [HikariCP configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby), [Spring Boot datasource properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html).

## Nhật ký trước merge — abort preview timeout khi controller ở node mất heartbeat

Khi chuẩn bị merge PR #30 (commit e033ef9922f3fb26d8037068839c76daad481f82, GitOps CI 48838452837 PASS), người vận hành patch abort UserAuth thành công nhưng chờ ReplicaSet userauthservice-588b49675b về 0 bị timeout.

SSM 5c7a83e8-b238-47e3-afef-24d762823cea xác nhận status.abort=true, active/stableRS vẫn 557cdf8595, preview còn spec.replicas=1 và phase Paused. SSM b6c94f9e-7d33-4efe-8b1a-66f0bccdf462 cho thấy hai controller argo-rollouts v1.10.2 cùng ở worker 10.10.10.229, restartCount=5, last exit=2; đọc log qua kubelet bị TLS handshake timeout. Leader lease chỉ được renew lúc 17:41:23 UTC dù Pod hiển thị Ready. SSM 9711ca5b-2136-4911-b2d6-7c26b685614c lúc khoảng 00:48 ngày 12/12 xác nhận node 1a NotReady, node lease dừng từ 17:45:29 UTC, trong khi hai worker 1b vẫn renew và Ready.

Đây là bằng chứng controller không xử lý được ý định abort tại thời điểm kiểm tra; không kết luận nguyên nhân gốc của worker là OOM chỉ từ restart hoặc memory requests. Pod Ready lưu trên node mất liên lạc không đủ chứng minh controller đang điều phối. Hướng phục hồi tạm được đưa cho người vận hành: cordon node 1a, graceful delete đúng các Pod rollouts-controller để ReplicaSet tạo Pod thay thế trên worker 1b; kiểm Pod mới/leader lease và UserAuth preview về 0 trước khi tiếp tục abort hai backend còn lại. Chưa chạy các mutation phục hồi này thay người vận hành.

Không tăng timeout hoặc sửa scaleDownDelaySeconds sau promote để che việc controller không reconcile. Không force-delete hoặc scale trực tiếp ReplicaSet preview trong bước chẩn đoán này. Node 1a còn cần điều tra riêng; sau phục hồi nên lưu resources/placement của controller vào GitOps để giảm việc cả hai replica cùng nằm trên một node.

Người vận hành đã cordon node 1a và graceful delete hai controller cũ. Hai controller thay thế 9kfmz/thl6j Ready trên hai worker 1b; leader lease chuyển sang 9kfmz và tiếp tục renew. UserAuth preview ReplicaSet đã về spec/current/ready=0/0/0. Đây mới là thành công ở mức điều phối; Pod cũ trên node mất liên lạc vẫn Terminating nên không suy ra mọi kết nối DB đã đóng.

SSM 6836eb84-9599-4d03-94ad-72c2538521fa khoảng 00:52 ngày 12/12 xác nhận UserAuth abort=true/Degraded như dự kiến, Post và Comment vẫn Paused. Post active/preview Ready trên worker 1b; Comment active đang được tạo lại và chưa Ready sau khi Pod ở node 1a mất liên lạc. CloudWatch DatabaseConnections vẫn ghi nhận max=58 trong các phút 00:49–00:51 (metric có độ trễ). Vì vậy bước tiếp theo chỉ abort Post preview sau kiểm active Ready, đợi Pod preview thực sự kết thúc, rồi kiểm Comment active và kết nối DB trước khi tiếp tục. Chưa merge/sync bản pool 5/1 ở thời điểm ghi nhận này.

Người vận hành xác nhận Post preview ReplicaSet về 0 và Pod postservice-78cdc95dcb-4x8x5 đã kết thúc. SSM b677be4e-3ccb-47a0-a1b8-10003ac60979 tiếp tục ghi nhận lỗi gốc Too many connections trong lần chạy trước của hai Comment Pod; tại lần đọc mới, active commentservice-5dbd5bc87f-sq6t2 đã 1/1 trên worker 1b, Service vẫn trỏ hash 5dbd5bc87f, preview n2t82 còn CrashLoopBackOff. CloudWatch max connections phút 00:55 giảm còn 50. Bước kế tiếp là abort riêng Comment preview sau kiểm đúng active Pod và node Ready. Tránh wait theo toàn bộ selector active/preview vì selector còn bao gồm Pod cũ Terminating trên node 1a mất liên lạc; chờ riêng Pod thay thế trên worker Ready kết thúc, không force-delete Pod cũ để làm sạch giao diện.

Người vận hành tiếp tục xác nhận cả ba backend Degraded/abort=true. SSM 502a00b2-90f4-4af8-9848-916907d8d859 xác minh ba preview ReplicaSet đều 0/0/0; ba active backend, gateway active và frontend Ready trên các worker 1b, web GET 200. Worker 1a vẫn NotReady,SchedulingDisabled, nhiều Pod cũ Terminating, Grafana thay thế Pending và Prometheus/Alertmanager cũ chưa kết thúc. Argo CD đã có Pod thay thế Ready trên worker 1b. CloudWatch DatabaseConnections các phút 00:56–00:58 vẫn có max=58; chưa có truy vấn session mới để khẳng định chủ của toàn bộ kết nối, không đoán rồi KILL session.

Trước hướng dẫn reboot riêng worker 1a, đã đối chiếu EC2 i-07d5ebe37110af3d9, IP 10.10.10.229, AZ 1a và tag Project=blogapp/Environment=dev/Role=worker. EC2 system/instance checks đều OK; console mới nhất 18:01:02 UTC không có dòng khớp OOM, hung-task, kernel panic hoặc I/O error trong output hiện có. Các kiểm tra này không chứng minh user space/kubelet đang khỏe. Bước tiếp theo được hướng dẫn cho người vận hành là reboot đúng worker này, giữ cordon, rồi kiểm kubelet/host/PVC trước khi mở scheduling và merge. Chưa thực hiện reboot thay người vận hành ở mốc ghi nhận này.

Người vận hành đã reboot worker 1a và gửi các Pod BlogApp đang Ready trên 1b. SSM 73c08167-f6d7-47ce-a6eb-5d54b602e9a6 xác nhận 1a Ready,SchedulingDisabled; năm PVC Bound, Argo CD Ready trên 1b, leader Rollouts vẫn renew. Monitoring dùng volume 1a còn Pending/Unknown trong lúc node giữ cordon; không gọi đây là nghiệm thu monitoring đã phục hồi. SSM c40e1178-dbcb-45a2-a9eb-0805dde0def3 lúc 01:05:36 ngày 12/12 xác nhận worker uptime một phút, available RAM khoảng 3.0Gi, memory PSI avg10/60/300=0, hai mẫu vmstat sau dòng đầu b=0/wa=0, kubelet/containerd active. I/O PSI avg10 đã hạ về khoảng 0.1%; trung bình dài còn phản ánh giai đoạn boot. Không thu được kernel error ở boot trước, nên vẫn chưa xác định trigger của lần mất heartbeat.

CloudWatch DatabaseConnections các phút 01:02 và 01:03 có Average/Maximum=30; phút 01:04 là 31. Đây là bằng chứng số kết nối đã giảm sau chuỗi abort/reboot, chưa phải bằng chứng pool 5/1 đã được deploy. Hướng dẫn tiếp theo là uncordon 1a, chờ Grafana/Prometheus/Alertmanager/Alloy Ready và đối chiếu volume trước khi merge PR #30.

Người vận hành đã uncordon 1a và cung cấp đủ kết quả chờ: Grafana rollout thành công, Prometheus/Alertmanager Ready, Alloy DaemonSet rollout thành công, bốn node Ready, mọi Pod monitoring đủ container Ready và năm PVC Bound. Dữ liệu này xác nhận phục hồi readiness sau reboot; không thay thế kiểm tính toàn vẹn lịch sử dữ liệu hoặc smoke nghiệp vụ. Đã đối chiếu PR #30 vẫn ở head e033ef9, không conflict và Helm render gate PASS; cập nhật bằng chứng pre-merge vào PR và chuyển PR khỏi Draft để người vận hành merge. Không merge hoặc promote thay người vận hành. Nghiệm thu tiếp theo: migration PreSync, green mới có effective pool 5/1, smoke preview, promote, rồi scale-down blue sau 180 giây.

## Kết luận sau merge và kiểm tra tải đọc

PR #30 đã được triển khai. Ba backend dùng pool max 5, minimum idle 1. Đã xác nhận smoke backend preview, gateway preview và HTTPS sau promote. Năm Rollout Healthy. Các bước chờ merge phía trên là nhật ký trước triển khai.

Lần chạy k6 với 3 VU trong 3 phút ghi nhận 1.425/1.425 check đạt, 0/1.427 HTTP request lỗi và p95 tổng 60,32 ms. Hikari báo max 5 trên mỗi backend và pending bằng 0 ở các mẫu quan sát. Đây là mốc tham chiếu tải đọc, chưa kiểm chứng mức bão hòa hay tác động riêng của việc đổi pool. Xem [kịch bản k6](../k6-dev-baseline.md) và [bộ câu hỏi phỏng vấn](PHONG-VAN.md).
