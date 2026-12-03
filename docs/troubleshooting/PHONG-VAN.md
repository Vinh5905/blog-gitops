# Ôn phỏng vấn: 4 tình huống chính và 1 tình huống dự phòng

Mục tiêu là giải thích được **vì sao chọn bước debug tiếp theo**, không phải nhớ 38 tên lỗi hoặc học thuộc một loạt lệnh. Hồ sơ có thật từ quá trình làm BlogApp dev; chỉ nhận phần việc mình đã tham gia và nói rõ phần được hỗ trợ.

## Bản đồ cần nhớ

| Ưu tiên | Câu chuyện | Một câu cốt lõi | Trạng thái bằng chứng |
| --- | --- | --- | --- |
| 1 | [Kubelet TLS/CSR](05-kubelet-serving-certificate-thieu.md) | Node Ready không đồng nghĩa kubelet HTTPS có serving cert hợp lệ | Đã xác minh lỗi cert và auto-approval trên worker mới |
| 2 | [CRD monitoring/SSA](09-monitoring-crd-annotation-qua-lon.md) | Cấu hình mong muốn khác operation thực sự được controller xử lý | Đã sửa payload script, CRD/workload phục hồi |
| 3 | [Signup/CORS](16-signup-failed-cors-dev-preview.md) | Web mở được chưa chứng minh browser gọi API được | Đã kiểm hai origin hợp lệ, origin lạ và release |
| 4 | [Worker NotReady/repo-server](12-worker-notready-reposerver-restart.md) | Đi từ dependency lỗi xuống node, khôi phục trước rồi tiếp tục RCA | Đã khôi phục; chưa chứng minh root cause |
| Dự phòng | [Trivy Router/BusyBox](22-trivy-frontend-router-busybox.md) | Vá đúng dependency và OS inventory, không nới gate | Full PR CI và image evidence theo SHA đã đạt |

Học kỹ hai câu chuyện đầu trước. Chọn CORS khi được hỏi application troubleshooting; chọn worker khi được hỏi incident handling. Trivy dùng cho câu hỏi DevSecOps, không cần đưa vào mọi câu trả lời.

## Khung kể chuyện chung

1. **Bối cảnh:** đang làm bước nào, biểu hiện và ảnh hưởng gì.
2. **Khoanh vùng:** đã loại trừ gì, bằng chứng nào dẫn tới giả thuyết tiếp theo.
3. **Hành động:** sửa đúng lớp nào, vì sao không chọn cách chữa nhanh thiếu cơ sở.
4. **Xác minh:** kiểm trên artifact, operation hay request thật; nêu điều gì chưa nghiệm thu.
5. **Phòng ngừa:** thay đổi nào đã lưu vào repo, phần nào mới là đề xuất.

Không cần đọc toàn bộ command. Nhớ mục đích của 2–3 lệnh quyết định, sau đó mở runbook khi phải thao tác.

## 1. Kubelet TLS: từ Node Ready đến serving certificate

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

## 2. Monitoring CRD: đọc operation thật thay vì chỉ đọc values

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

## 3. CORS: lỗi trình duyệt cần tái hiện request thật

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

> Khi sync Tempo, Argo CD báo không kết nối được repo-server. Em kiểm Pod và EndpointSlice rồi thấy container restart vì liveness, node có thời điểm mất heartbeat; Metrics API cũng bị ảnh hưởng. Em thử SSM nhưng cả session và Run Command không lấy được số liệu nên kiểm thêm EC2 status và console. Sau khi cordon, em reboot đúng worker để khôi phục truy cập, rồi chuyển repo-server sang worker còn lại và xác minh Tempo deploy thành công. Em chưa kết luận nguyên nhân là OOM vì không có log chứng minh; phân bổ workload và điều tra nguyên nhân gốc vẫn là việc cần hoàn thiện.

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

**Điều phải nói rõ:** chưa xác nhận requests/placement fix lâu dài, không tự nhận giảm MTTR hay ngăn tái phát bằng số liệu chưa đo.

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
