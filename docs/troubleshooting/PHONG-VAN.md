# Ôn phỏng vấn: ba ca trọng tâm và hai ca dự phòng ngày 12/12/2026

Mục tiêu là giải thích được **vì sao chọn bước debug tiếp theo**, không phải nhớ 47 tên lỗi hoặc học thuộc một loạt lệnh. Hồ sơ có thật từ quá trình làm BlogApp dev; chỉ nhận phần việc mình đã tham gia và nói rõ phần được hỗ trợ. [Tổng hợp 11/12](BUOI-11-12-2026.md) ghi đủ các lỗi; ở đây chỉ học sâu ba câu chuyện.

**Ôn DR 16/12** · [Danh tính control plane](50-dr-control-plane-identity.md) · [Terraform và NLB](51-dr-terraform-target-drift.md) · [Alloy Pending](52-alloy-pending-after-dr.md)

**Câu hỏi Kubernetes thường gặp:** [CrashLoopBackOff — phân biệt lỗi init và lỗi ứng dụng](47-kubernetes-crashloopbackoff.md). Dùng hai ca 41 và 43 để luyện trả lời trong một phút.

## Bản đồ cần nhớ

| Ưu tiên | Câu chuyện | Một câu cốt lõi | Trạng thái bằng chứng |
| --- | --- | --- | --- |
| 1 | [Truststore/init chạy lại](41-rds-truststore-init-restart-alias.md) | emptyDir còn dữ liệu, script phải chịu được chạy lặp | Tái hiện Docker; sáu workload, Job và request thật đã kiểm |
| 2 | [Trivy/glibc/migration](40-trivy-glibc-runtime-migration.md) | Vá đủ artifact, giữ gate | Ba migration/main release đạt; PR gate mới chưa thêm |
| 3 | [Worker NotReady/repo-server](12-worker-notready-reposerver-restart.md) | Khôi phục dependency, tách recovery khỏi RCA | Đã recovery/deploy baseline/uncordon; trigger pressure chưa rõ |

Học kỹ truststore trước vì có root cause và controlled reproduction rõ. Chọn glibc cho DevSecOps/release, worker cho incident/Linux/Kubernetes. Các ca CSR, CRD, CORS ở nửa sau là dự phòng theo câu hỏi, không bắt buộc học thêm cùng lúc.

## Ba bài trả lời chính

### A. Truststore — khoảng 90 giây

> Sau node recovery, backend vẫn không Ready. Em đọc từng container và thấy init UserAuth restart 39 lần, keytool báo alias đã tồn tại. Em kiểm vòng đời emptyDir và tái hiện bằng CA thật: lần đầu import được, lần hai lỗi. Script giả định thư mục rỗng nên không chịu được re-execution. Em sửa cả backend và migration template, dọn file sinh ra rồi rebuild từ CA nguồn read-only, giữ non-root. Em thử lặp ở UID 999/10001, kiểm ba certificate và sáu workload render. Sau CI/merge, ba migration Job Complete, preview và smoke qua gateway PASS rồi mới promote. Em chưa chủ động thử init restart lặp trên cluster đang phục vụ; bằng chứng chạy lặp là Docker.

**Ba ý phải hiểu:** container restart khác Pod mới; idempotent khác bỏ qua lỗi; lint khác kiểm logic/phạm vi.

**Lệnh quyết định:** `.status.initContainerStatuses`, `logs -c rds-truststore --previous`, rồi đối chiếu hai template. Không học Pod ID cũ.

**Câu hỏi khó:** “Xóa Pod là xong?” — Có thể hết tạm nhờ emptyDir mới, lần re-execution sau vẫn lỗi. “Vì sao rm an toàn?” — Chỉ dọn output do init sở hữu; CA nguồn riêng/read-only, app chưa bắt đầu dùng store.

### B. glibc và migration gate — khoảng 90 giây

> PR thêm Agent bị Trivy chặn ở glibc Ubuntu, không phải JAR Agent. Em đọc package/fixed version rồi nâng libc-bin/libc6/locales, giữ security gate. Sau khi bốn app Dockerfile được vá, PR xanh nhưng main fail Flyway migration. Em kiểm build graph thấy shared migration base còn package cũ và job này chỉ chạy main, nên lần review đầu đã bỏ sót phạm vi. Em vá base chung, build/scan ba target và kiểm CLI/non-root. Run lỗi trước publish app được nhưng GitOps PR skip vì migration chưa qua; bộ release thiếu evidence chưa được cập nhật bằng luồng đó. Sau run mới đạt, em đối chiếu tám digest. Bài học là inventory đủ artifact; PR migration gate là cải tiến chưa triển khai.

**Ba ý phải hiểu:** digest pin không chống CVE mới; publish khác desired state đổi; 0 finding theo policy không phải zero mọi lỗ hổng.

**Lệnh quyết định:** `gh run view --log-failed`, đọc Trivy JSON đúng artifact/SHA, scan đủ ba migration `--target`.

**Câu hỏi khó:** “PR xanh sao main đỏ?” — Hai event chạy tập job khác nhau. “Có ignore CVE cho nhanh không?” — Không, nâng package có bản vá và giữ fail-on-policy.

### C. Worker/Argo CD — khoảng 90 giây

> Alloy sync lỗi repo-server connection refused. Em kiểm endpoint, Pod và node. Worker1a mất heartbeat, load gần 30 trên 2 vCPU, nhiều task block, I/O wait cao và RAM available thấp. Em chưa kết luận OOM vì exit143 và kernel log chưa chứng minh. Em cordon, recovery có kiểm soát và chuyển repo-server sang node khỏe. Endpoint mới Ready nhưng controller/Redis/server còn bị ảnh hưởng nên sync chưa chạy; em khôi phục tiếp dependencies rồi kiểm operation và ports OTLP thực tế. Em đưa resource baseline/topology mềm vào infra, deploy và uncordon khi node ổn. Dịch vụ đã hồi phục, process/device gây pressure ban đầu vẫn chưa chốt.

**Ba ý phải hiểu:** load khác CPU%; cordon không evict; requests/spread không là bằng chứng root cause đã sửa.

**Lệnh quyết định:** Pod+EndpointSlice; `vmstat 1 5`/`free -h`/PSI/journal; operation marker và sync mới.

**Câu hỏi khó:** “Reboot là giải pháp?” — Là recovery có ảnh hưởng, không phải RCA. “Repo-server Ready sao vẫn lỗi?” — Chuỗi reconcile còn có controller và Redis; endpoint xanh chỉ kiểm một lớp.

## Lộ trình ôn gọn

### Chọn đúng câu chuyện trong 10 giây

| Khi được hỏi | Mở đầu bằng tác động | Bằng chứng nên vẽ lên bảng |
|---|---|---|
| Em từng sửa lỗi chỉ xảy ra sau restart chưa? | Backend kẹt trước khi JVM ứng dụng khởi động | [41](41-rds-truststore-init-restart-alias.md) · cùng volume, lần import thứ hai trùng alias |
| CI xanh mà release vẫn hỏng thì sao? | Image ứng dụng qua gate, job migration trên main vẫn chặn release | [40](40-trivy-glibc-runtime-migration.md) · vẽ hai nhánh build và điểm hội tụ trước GitOps |
| Một lần em phải xử lý sự cố khó chẩn đoán? | GitOps không render được, ngay cả đường lấy log cũng timeout | [12](12-worker-notready-reposerver-restart.md) · vẽ controller → repo-server và API server → kubelet |
| Blue-Green tốn gì ngoài CPU và RAM? | Preview không kết nối được MySQL dù active vẫn trả 200 | [43](43-mysql-connection-budget-bluegreen.md) · tính 60 → 45 → 30 |
| Vì sao tự scale-in mất hơn 5 phút? | Controller nằm trên chính node cần thu hồi | [46](46-autoscaler-self-eviction.md) · tách hai lần đánh giá và thời gian ELB drain |

**Chỉ có 15 phút ôn:** dành 5 phút cho mỗi ca chính. Kể 60 giây không nhìn tài liệu, vẽ quan hệ giữa các thành phần, rồi tự trả lời hai câu dưới đây. Hai ca cuối chỉ mở khi được hỏi về capacity hoặc autoscaling.

1. **Bằng chứng nào sẽ khiến em đổi giả thuyết?** Ví dụ, nếu init chạy trong Pod mới với volume sạch vẫn báo trùng alias ngay lần đầu, cần kiểm tra cách tạo alias trong cùng một lượt import.
2. **Em kiểm tra đúng đối tượng chưa?** HTTP 200 qua active không xác nhận Green. Image app xanh không xác nhận migration. Node Ready không xác nhận Argo CD đã áp dụng đúng revision.

### Hai câu trả lời dự phòng, mỗi câu khoảng 45 giây

**MySQL.** “Lúc triển khai song song, UserAuth preview không khởi động được. Em lần từ lỗi Hibernate xuống JDBC và thấy Too many connections. Ba backend cùng dùng một MySQL instance giới hạn 60 kết nối. Hai màu nhân ba service nhân pool 10 đã bằng toàn bộ giới hạn. Nhóm em giảm pool xuống tối đa 5, idle tối thiểu 1 và kiểm tra từng revision. Smoke test qua HTTPS đạt. Đổi lại, khi tải tăng có thể phải chờ lấy kết nối nên em theo dõi pending, timeout và độ trễ.”

**Autoscaler.** “Em kiểm tra node bị cordon rồi mà AWS vẫn ghi nhận ba worker. Event cho thấy controller vừa di chuyển khỏi chính node đó. Pod mới đánh giá lại từ đầu. Lần sau em thấy ScaleDownEmpty, CloudTrail ghi đúng role đã giảm desired và EC2 cuối cùng terminated. Em xác nhận hai worker Ready, đủ replica và chạy smoke HTTPS. Em chỉ có bằng chứng sau khi thu hồi, chưa đo gián đoạn xuyên suốt.”

Lượt một tự kể ba bài, mỗi bài 60–90 giây. Lượt hai mở hồ sơ sâu và giải thích mục đích từng lệnh. Lượt ba nhờ người khác hỏi “evidence nào chứng minh?” và “còn gì chưa làm?”. Không cần thuộc CVE/commit/instance ID, cần hiểu quan hệ nguyên nhân và giới hạn kết luận.

## Khung kể chuyện chung

1. **Bối cảnh:** đang làm bước nào, biểu hiện và ảnh hưởng gì.
2. **Khoanh vùng:** đã loại trừ gì, bằng chứng nào dẫn tới giả thuyết tiếp theo.
3. **Hành động:** sửa đúng lớp nào, vì sao không chọn cách chữa nhanh thiếu cơ sở.
4. **Xác minh:** kiểm trên artifact, operation hay request thật; nêu điều gì chưa nghiệm thu.
5. **Phòng ngừa:** thay đổi nào đã lưu vào repo, phần nào mới là đề xuất.

Không cần đọc toàn bộ command. Nhớ mục đích của 2–3 lệnh quyết định, sau đó mở runbook khi phải thao tác.

## Dự phòng 1. Kubelet TLS: từ Node Ready đến serving certificate

### Cách kể trong khoảng một phút

> Khi triển khai dev, em gặp kubectl logs/exec lỗi TLS dù node vẫn Ready. Em xác định request lấy log phải đi từ API server tới kubelet, khác đường kubelet gửi heartbeat. Em kiểm journal kubelet và thấy không có serving certificate, rồi đối chiếu CSR, signer và SAN với node. Sau khi duyệt đúng CSR, đường truy cập phục hồi. Em đưa controller tự duyệt có điều kiện vào GitOps và thử bằng worker mới; log controller xác nhận CSR được tự approve. Renewal khi gần hết hạn thì em chưa nghiệm thu.

### Những điểm phải giải thích được

- Client certificate xác thực kubelet khi gọi API; serving certificate giúp phía gọi kubelet xác minh endpoint HTTPS.
- CSR là yêu cầu ký; approver, signer và kubelet nhận certificate là các bước khác nhau.
- Không approve toàn bộ CSR, không dùng insecure để che thiếu cert.
- Bằng chứng tốt là requester/SAN hợp lệ, certificate issued, logs/metrics phục hồi và log auto-approver của worker mới.

### Hai lệnh cần hiểu

~~~bash
k get csr --sort-by=.metadata.creationTimestamp
k get csr "$csr" -o jsonpath='{.spec.request}' |
  base64 -d | openssl req -noout -text
~~~

Biến csr chỉ đặt sau khi chọn từ danh sách hiện tại. Lệnh đầu tìm yêu cầu ký; lệnh sau xem identity và SAN, không duyệt tự động.

**Nếu bị hỏi khó:** controller hiện không kiểm EC2/ASG qua AWS API; không nhận đây là cơ chế attestation EC2 hoàn chỉnh. Xem điều kiện approve và lệnh đầy đủ trong hồ sơ 05.

## Dự phòng 2. Monitoring CRD: đọc operation thật thay vì chỉ đọc values

### Cách kể trong khoảng một phút

> Khi cài monitoring, một số Pod chạy nhưng Prometheus/Alertmanager không lên đủ. Em đọc lỗi sync và thấy annotation CRD vượt giới hạn. Application đã khai báo ServerSideApply nhưng em đối chiếu operation thực tế thì script lại gửi sync rỗng. Em sửa payload để truyền options rõ ràng, gắn run ID để theo dõi đúng lần sync và lưu sửa script vào Git. Sau đó em kiểm CRD Established, Operator reconcile, StatefulSet/PVC và cuối cùng Application Synced/Healthy/Succeeded. Operator từng cần restart sau khi CRD được cài đủ vì lần khởi động trước thiếu API.

### Những điểm phải giải thích được

- Giới hạn annotation là 256KiB cho annotations, không phải CRD schema chỉ được 256KiB.
- Client-side apply có thể phình last-applied-configuration; SSA có field ownership khác.
- Trong case này, spec đúng nhưng manual operation được script tạo chưa truyền options cần thiết.
- SSA và RespectIgnoreDifferences có chức năng khác nhau.
- Succeeded, Synced và Healthy không phải cùng một trạng thái; marker tránh đọc nhầm operation cũ.

### Lệnh quyết định

~~~bash
k -n argocd get application platform-monitoring-dev \
  -o jsonpath='{.spec.syncPolicy.syncOptions}{"\n"}{.status.operationState.operation.sync.syncOptions}{"\n"}{.status.operationState.message}{"\n"}'
~~~

**Nếu bị hỏi khó:** không khẳng định mọi đường sync Argo CD đều bỏ options của Application. Kết luận gắn với manual operation/script và phiên bản đã đối chiếu. Không xóa CRD/PVC để “cài lại cho sạch”.

## Dự phòng 3. CORS: lỗi trình duyệt cần tái hiện request thật

### Cách kể trong khoảng một phút

> Frontend dev mở được nhưng signup failed. Em kiểm origin và phản hồi của backend thay vì chỉ thử curl không có Origin. Allowlist lúc đó chưa khớp domain dev và origin của tunnel preview. Em đưa allowed origins thành cấu hình theo môi trường cho ba backend, test hai origin được phép và một origin lạ. Em kiểm trên green rồi promote, sau đó smoke test signup/login và các API liên quan. Em vẫn giữ JWT và ownership checks, không dùng wildcard để làm request qua.

### Những điểm phải giải thích được

- CORS không thay authentication; browser origin khác với JWT identity.
- Preflight OPTIONS có thể xảy ra trước request nghiệp vụ; cần kiểm headers và request POST thật.
- Curl không gửi Origin hoặc không thực thi browser policy có thể cho kết quả gây hiểu nhầm.
- Preview frontend không mặc nhiên gọi toàn bộ backend green.
- Lần sửa có cả positive và negative tests; không phải chỉ thấy signup hết lỗi.

### Kiểm chứng cần nhớ

Dùng curl OPTIONS có Origin để khoanh vùng, rồi dùng browser kiểm flow thật. Xem đầy đủ lệnh ở hồ sơ 16. Không cần nhớ URL signup nếu route source đã thay đổi; lấy exact URL từ Network của lần tái hiện.

**Nếu bị hỏi khó:** các microservice không tự làm browser cross-origin nếu frontend và API cùng public origin. Cần nhìn đúng edge/proxy/backend và forwarded headers.

## 4. Worker chập chờn: kể trung thực về incident recovery

### Cách kể trong khoảng một phút

> Ở lần 04/12 khi sync Tempo, cả SSM session và Run Command không lấy được số liệu, nên em dùng thêm EC2 status/console rồi recovery worker. Lần 11/12 session lỗi nhưng Run Command vẫn lấy được pressure diagnostics; em tách hai mốc để không kể nhầm. Sau recovery chuỗi Argo CD, Alloy sync được và baseline resource/placement đã deploy. Root cause gây nghẽn vẫn mở.

### Những điểm phải giải thích được

- Connection refused là lỗi tại dependency endpoint; chưa chứng minh chart Tempo sai.
- Cordon không di chuyển Pod hiện có; rollout tạo Pod thay thế mới được scheduler đặt ở node phù hợp khác.
- EC2 checks OK không thay kubelet/application health.
- Tổng memory limits 218% không phải RAM usage 218%; RAM sau boot không cho biết RAM trước boot.
- Reboot là recovery có ảnh hưởng workload, không phải bản vá root cause.
- Replica/PVC trong một AZ không tự có HA nhiều AZ.

### Ba lệnh định hướng

~~~bash
k -n argocd get pods -o wide
k describe node "$affected_node"
k top nodes
~~~

**Nếu bị hỏi vì sao không chỉ restart repo-server:** probe failure và mất heartbeat ở node cùng xuất hiện, SSM cũng lỗi; cần nhìn lớp thấp hơn. Restart trên cùng node không giải quyết được node mất khả dụng.

**Điều phải nói rõ:** baseline requests/limits và topology mềm đã merge/deploy qua infra PR #13; chưa đo ngăn tái phát hay MTTR, chưa có full live resource dump của tám container. Bài trả lời chính C ở trên là mốc cập nhật.

## Dự phòng: Trivy chặn release

Kể ngắn quy trình: đọc artifact đúng SHA → phân biệt dependency source với package OS → vá Router rồi vá BusyBox → test/build/rescan → full PR checks và release evidence. Một bản dependency sửa một CVE chưa chắc hết các advisory khác.

Không cần nhớ các số CVE/version. Nhớ rằng team đã giữ gate, không thêm suppression để xanh và báo cáo không có HIGH/CRITICAL chỉ gắn với lần scan/policy cụ thể.

## Tự kiểm trước khi vấn đáp

- Mình có giải thích được tại sao bước debug tiếp theo hợp lý không?
- Có bằng chứng nào phân biệt giả thuyết với nguyên nhân đã xác minh?
- Thay đổi nào đã lưu vào Git, thay đổi nào chỉ là recovery live?
- Kết quả nào là Pod Ready, kết quả nào là request/delivery thật?
- Nếu hỏi phần chưa làm, mình có nói đúng giới hạn không?

Chỉ mở các hồ sơ còn lại khi được hỏi thêm. Mục lục đầy đủ ở [README](README.md).
