# 41. Init container chạy lại làm truststore lỗi alias đã tồn tại

- **Ưu tiên phỏng vấn:** rất cao — có log nguyên nhân trực tiếp, tái hiện được và bản sửa nhỏ nhưng có ý nghĩa về vòng đời Kubernetes.
- **Ngày xảy ra/bổ sung:** 11/12/2026, giờ Việt Nam.
- **Ảnh hưởng:** backend không Ready sau sự cố node; release còn phải đi qua các migration hook và blue-green preview.
- **Trạng thái:** đã sửa hai Helm template, kiểm chạy lặp trong Docker, triển khai và nghiệm thu request thật. Chưa chủ động thử một vòng restart init trên cluster đang phục vụ.

## 1. Bối cảnh: vì sao cần init container này?

Ba backend kết nối RDS bằng TLS. Trước khi Java/Flyway chạy, init container `rds-truststore` đọc CA bundle ở `/rds-ca/rds-ca.pem`, tách các certificate và dùng `keytool` tạo PKCS12 tại `/var/run/blogapp-rds/truststore.p12`. Container chính chỉ đọc truststore đó.

~~~text
ConfigMap CA nguồn, mount read-only tại /rds-ca
        |
        v
init rds-truststore: awk tách PEM -> keytool import
        |
        v
emptyDir tại /var/run/blogapp-rds
        |
        v
Java app hoặc Flyway đọc truststore.p12 để xác minh RDS
~~~

Đây là **truststore chứa CA tin cậy**, không phải nơi lưu mật khẩu database hoặc private key của RDS. `changeit` trong lệnh là mật khẩu bảo vệ định dạng store, không phải credential đăng nhập RDS.

## 2. Bằng chứng quyết định

Pod lịch sử `userauthservice-6b65fb64b8-pbq8q` có init container `CrashLoopBackOff`, exit 1, 39 lần restart. Container ứng dụng cũ còn hiện `Unknown`, nhưng log init chỉ ra lỗi cụ thể:

~~~text
keytool error: java.lang.Exception: Certificate not imported, alias <rds-ca-1> already exists
~~~

Cùng thời điểm, ba node đều Ready; mẫu `top nodes` khoảng 7–8% CPU và 59–68% RAM. Vì vậy không tiếp tục quy mọi Pod lỗi cho node đang NotReady. Các backend cũ khác cũng không Ready, nhưng log duplicate alias được thu trực tiếp ở UserAuth; không tự khẳng định cả ba đã có cùng một log.

| Dấu hiệu | Kết luận phù hợp | Điều chưa được chứng minh |
| --- | --- | --- |
| Init đã có lần chạy, exit 1 và log alias tồn tại | Script đã chạy và thất bại khi import | Không phải chỉ đang đợi image |
| Alias `rds-ca-1` đã nằm trong store | Lần chạy này gặp dữ liệu được tạo trước đó | Không chứng minh CA nguồn sai/hết hạn |
| Node đã Ready nhưng init vẫn lặp lỗi | Recovery node chưa đủ để recovery ứng dụng | Không chứng minh RDS đang hỏng |
| Script cũ chạy lần hai thất bại trong Docker | Có thể tái hiện tính không an toàn khi chạy lại | Không tái hiện toàn bộ sự cố kernel/node |

## 3. Nguyên nhân gốc: nhầm vòng đời container với vòng đời volume

`emptyDir` tồn tại theo Pod, không bị xóa chỉ vì một container crash/restart. Khi Pod bị xóa, volume này cũng mất. Init container có thể phải thực thi lại; không được thiết kế như một đoạn script chắc chắn chỉ chạy đúng một lần. Đây là hai đặc tính cần đối chiếu trong [tài liệu emptyDir](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir) và [init container](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/).

Script cũ luôn import `rds-ca-1.pem` với alias `rds-ca-1` vào **cùng file store**. Lần đầu thành công. Lần sau, file còn đó và alias đã tồn tại nên `keytool` trả lỗi. `/bin/sh -ec` kết thúc script khi lệnh thất bại; init không hoàn thành, app không được khởi động bình thường.

Điểm thiếu là **idempotency**: chạy lại với cùng nguồn CA phải tạo ra cùng một truststore hợp lệ, kể cả khi thư mục làm việc có kết quả cũ hoặc kết quả dở dang. Không kết luận mọi lần node reboot đều bắt buộc chạy lại init; lỗi nằm ở việc script không chịu được trường hợp nó thực sự bị chạy lại.

## 4. Quy trình chẩn đoán khi gặp lại

Chạy trên **SSM control plane**, dùng helper `k` trong [README](README.md). Nhập tên Pod lấy từ output hiện tại, không copy Pod ID lịch sử.

~~~bash
k get nodes -o wide
k -n blogapp-dev get pods -l app=userauthservice -o wide
printf 'Pod cần kiểm tra: '
read -r pod
k -n blogapp-dev get pod "$pod" \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" state="}{.state}{" restarts="}{.restartCount}{" previous="}{.lastState}{"\n"}{end}'
k -n blogapp-dev describe pod "$pod"
k -n blogapp-dev logs "$pod" -c rds-truststore --tail=60
~~~

Nếu container đã restart, lấy thêm log lần trước; lỗi “previous terminated container not found” chỉ có nghĩa chưa có log previous để đọc:

~~~bash
k -n blogapp-dev logs "$pod" -c rds-truststore --previous --tail=60
~~~

Đọc riêng ba lớp: Events/image pull → init state/log → app state/log. `Init:0/1` cùng restart=0, không có container ID và chỉ có Events `Pulling` đi theo [hồ sơ 14](14-image-pull-cham-postservice-init.md), không áp ngay chẩn đoán duplicate alias.

## 5. Bản sửa thực tế và vì sao an toàn trong thiết kế này

Sửa **cả hai nơi**:

- [backend-rollouts.yaml](../../charts/blogapp/templates/backend-rollouts.yaml): sinh ba backend Rollout có truststore.
- [migration-jobs.yaml](../../charts/blogapp/templates/migration-jobs.yaml): sinh ba migration Job có truststore.

Thêm đúng dòng dọn file sinh ra ngay sau `cd`:

~~~sh
cd /var/run/blogapp-rds
rm -f -- truststore.p12 rds-ca-*.pem
awk '
  /-----BEGIN CERTIFICATE-----/ { file = sprintf("rds-ca-%d.pem", ++cert) }
  file != "" { print > file }
  /-----END CERTIFICATE-----/ { close(file); file = "" }
' /rds-ca/rds-ca.pem
for cert in rds-ca-*.pem; do
  test -s "$cert"
  keytool -importcert -noprompt -storetype PKCS12 \
    -keystore truststore.p12 -storepass changeit \
    -alias "${cert%.pem}" -file "$cert"
done
~~~

`cd` thất bại thì shell `-e` dừng, không chạy dọn ở thư mục khác. `rm` chỉ chạm file kết quả trong thư mục làm việc của init, không xóa CA nguồn ở mount read-only khác. Dọn cả PEM cũ tránh file thừa từ bundle trước; dọn store tránh alias trùng và kết quả import mới chỉ thành công một phần.

Init hoàn thành trước khi container chính bắt đầu dùng kết quả. Trong thiết kế hiện tại không có một tiến trình app đồng thời đọc store trong lúc init rebuild; vì vậy rebuild từ đầu là cách đơn giản phù hợp. Nếu đổi sang sidecar cập nhật certificate khi app đang chạy, phải xem lại atomic replace và việc Java reload truststore, không tái dùng nguyên giả định này.

Không cần chạy root: app init UID/GID/fsGroup 999, migration init UID/GID/fsGroup 10001; volume làm việc có quyền phù hợp. Không đặt Java Agent ở `ENV JAVA_TOOL_OPTIONS` toàn image vì như vậy `keytool` trong init cũng có thể bị instrument; cấu hình tracing hiện chỉ cấp cho container app.

### Vì sao không chọn các cách chữa nhanh khác?

| Cách làm | Vấn đề |
| --- | --- |
| Thêm `|| true` sau keytool | Che lỗi CA hỏng hoặc store chưa đủ certificate, cho app chạy với đầu vào sai |
| Thấy alias có rồi thì bỏ qua tất cả | Có thể giữ store dở dang/cũ, không đồng bộ chính xác bundle nguồn |
| Xóa Pod cũ rồi coi như đã sửa | Pod mới có emptyDir mới nên có thể hết tạm thời, script vẫn lỗi khi chạy lại |
| Đổi credential RDS hoặc tắt TLS | Không xử lý nguyên nhân đã thấy trong log |
| Xóa PVC/EBS | Truststore này dùng emptyDir; thao tác PVC vừa sai lớp vừa có nguy cơ mất dữ liệu khác |

## 6. Kiểm chứng: phân biệt local, CI và cluster

**Tái hiện có kiểm soát đã làm:** dùng CA bundle thật, image app chạy UID 999 và image migration UID 10001, root filesystem read-only, mạng tắt, thư mục làm việc tmpfs. Script cũ lần đầu thành công, lần hai lỗi alias; script mới chạy lặp thành công, dọn được PEM dư `rds-ca-999.pem`, `keytool -list` có ba trusted certificate. Đây là bằng chứng về script/permission, không phải thử restart init lặp trên cluster.

**Review phạm vi:** lần đầu mới lưu bản sửa backend template; Helm vẫn lint/render PASS vì template migration cũ vẫn hợp lệ về cú pháp. Kiểm diff và nội dung render phát hiện còn thiếu, sau đó cập nhật đủ hai file/sáu workload. Bài học: lint PASS không có nghĩa mọi đường chạy đều có thay đổi mong muốn.

Chạy trên **Git Bash ở repo GitOps**, kiểm lại hai template và bản render; không deploy trong bước này:

~~~bash
cd /d/blog-gitops
git diff -- charts/blogapp/templates/backend-rollouts.yaml \
  charts/blogapp/templates/migration-jobs.yaml
helm lint charts/blogapp --namespace blogapp-dev \
  -f environments/dev/values.yaml \
  -f environments/dev/release-values.yaml --set chartMode=app
helm template blogapp charts/blogapp --namespace blogapp-dev \
  -f environments/dev/values.yaml \
  -f environments/dev/release-values.yaml --set chartMode=app \
  --show-only templates/backend-rollouts.yaml \
  --show-only templates/migration-jobs.yaml
git diff --check
~~~

Đối chiếu từng `rds-truststore`: image đúng digest, dòng cleanup trước awk, mount nguồn read-only, output là emptyDir và UID đúng. Khi cần bằng chứng lặp lại tự động, nên thêm test thực thi script với hai lần chạy; **chưa tuyên bố đã có test này trong CI**.

**CI và deployment đã đạt:** [GitOps PR #25](https://github.com/Vinh5905/blog-gitops/pull/25), merge `4b195589e580f116a0979f48c9657eb7475f897d`; [CI 48730793421](https://github.com/Vinh5905/blog-gitops/actions/runs/48730793421) đạt Helm và Checkov. Ba Job migration mới Complete; log init Post mới có ba lần `Certificate was added to keystore`.

Hai Job trước đó `DeadlineExceeded` khi chờ image là lỗi riêng. PreSync hook chặn bước triển khai chính cho đến khi hook thành công; không suy ra dòng cleanup đã chữa tốc độ tải image. Xem [sync phases](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/) và [hồ sơ image pull](14-image-pull-cham-postservice-init.md).

Sau deploy, kiểm trên control plane:

~~~bash
k -n blogapp-dev get jobs \
  -o 'custom-columns=NAME:.metadata.name,ACTIVE:.status.active,SUCCEEDED:.status.succeeded,FAILED:.status.failed,REASON:.status.conditions[*].reason'
k -n blogapp-dev get rollouts.argoproj.io \
  -o 'custom-columns=NAME:.metadata.name,PHASE:.status.phase,ACTIVE:.status.blueGreen.activeSelector,PREVIEW:.status.blueGreen.previewSelector'
k -n argocd get application blogapp-dev \
  -o 'custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status,PHASE:.status.operationState.phase'
~~~

Job Complete chỉ xác nhận Job đó thành công; còn phải kiểm preview Ready và smoke API. Kết quả thực tế: smoke trực tiếp backend preview, smoke qua gateway preview đều PASS; promote có kiểm soát, năm Rollout Healthy/Ready=1, Application Synced/Healthy và smoke HTTPS PASS. Sau release Java Agent tiếp theo, người vận hành cũng xác nhận lại smoke HTTPS PASS.

## 7. Cách kể phỏng vấn trong 90 giây

> Sau khi khôi phục worker, backend vẫn không Ready. Em không tiếp tục reboot mà kiểm từng container. Log init UserAuth báo alias rds-ca-1 đã tồn tại, 39 lần restart. Em nhận ra script tạo truststore giả định luôn gặp thư mục rỗng, trong khi emptyDir sống theo Pod và có thể còn dữ liệu khi container chạy lại. Em tái hiện bằng CA thật: lần đầu thành công, lần hai thất bại. Em sửa cả template backend và migration để dọn file sinh ra rồi dựng lại store, giữ CA nguồn read-only và quyền non-root. Em kiểm bản sửa chạy lặp, đủ ba certificate và đủ sáu workload được render. Sau CI và merge, ba migration Job hoàn thành; preview, smoke và promote đều đạt. Bài học là init phải chịu được re-execution, và lint YAML không chứng minh logic chạy lại đúng. Em chưa thử cưỡng bức một vòng restart init trên cluster đang phục vụ.

## 8. Câu hỏi đào sâu nên trả lời được

### Làm sao thiết kế thí nghiệm để chứng minh bản sửa?

Giữ nguyên CA đầu vào, UID và đường mount. Thay đổi duy nhất giữa hai lượt là có giữ lại dữ liệu đích hay không. Nếu mỗi lần chạy Docker đều tạo filesystem mới, test dễ xanh dù lỗi vẫn tồn tại.

| Ca kiểm tra | Kỳ vọng và cách đọc kết quả | Bằng chứng |
|---|---|---|
| Script cũ, thư mục sạch rồi chạy lại trên cùng dữ liệu | Lần một thành công, lần hai trùng alias | Đã tái hiện local |
| Script sửa, cùng đầu vào và dữ liệu đích qua nhiều lượt | Mỗi lượt thành công, truststore chứa đủ ba cert | Đã kiểm local với UID 999 và 10001 |
| Dừng giữa lượt import rồi chạy lại | Loại phần sinh dở và dựng lại đủ store | Ca hồi quy đề xuất |
| Bundle hỏng hoặc trống | Init phải thất bại, không cho app dùng store thiếu CA | Ca âm đề xuất |
| CA đổi nhưng số cert giữ nguyên | So fingerprint với nguồn mới, phát hiện store cũ dù số lượng vẫn đúng | Ca rotation đề xuất |

**Điểm phân biệt khi debug.** Ghi lại UID của Pod trước và sau sự cố. Với cùng UID, xem số lần restart riêng của init và log lần trước. Với UID mới và emptyDir mới, ưu tiên kiểm tra script có tạo hai alias giống nhau trong một lần chạy hoặc có nạp sẵn store từ nguồn khác không.

~~~sh
k -n blogapp-dev get pods -l app=userauthservice -o 'custom-columns=POD:.metadata.name,UID:.metadata.uid,HASH:.metadata.labels.rollouts-pod-template-hash,INIT:.status.initContainerStatuses[*].name,RESTARTS:.status.initContainerStatuses[*].restartCount'
~~~

**Vì sao không thêm `|| true`?** Cách này cũng nuốt lỗi quyền ghi, bundle hỏng và lỗi đọc file. Nếu xóa Pod để lấy emptyDir mới thì có thể tạm chạy lại, nhưng chưa chứng minh lần init tiếp theo trên cùng volume sẽ thành công. Trong thiết kế này chỉ được dựng lại đầu ra do init sở hữu. Không áp dụng cách dọn file đó cho kho khóa dùng chung.

**Tại sao emptyDir mà dữ liệu lại còn?** “Temporary” nghĩa là theo vòng đời Pod; không phải mỗi lần container restart đều tạo mới. Pod mới khác Pod cũ, kể cả cùng tên.

**Idempotent có nghĩa phải giữ nguyên từng byte/mtime?** Ở đây mục tiêu là lặp thao tác tạo ra truststore đúng tập CA và exit thành công; không yêu cầu metadata của file không thay đổi.

**Import bị lỗi ở certificate thứ hai thì sao?** Lần retry dọn toàn bộ output và làm lại; tránh kế thừa store nửa chừng. Vẫn fail-fast nếu nguồn không hợp lệ.

**Vì sao không dùng một init image chung nhỏ hơn?** Có thể cân nhắc, nhưng phải quản lý keytool/runtime, pin digest và scan image bổ sung. Bản sửa hiện tại tận dụng image đã có và không mở rộng phạm vi sự cố.

**Nếu CA bundle đổi thì sao?** Rebuild lấy bundle nguồn hiện tại cho lần init đó. ConfigMap đổi không tự bảo đảm app đang chạy reload store; rotation/restart là một luồng riêng chưa nghiệm thu ở ca này.

**Ba cert nhập được đã chứng minh database kết nối chưa?** Chưa. Cần Job Flyway thành công, app readiness và request thực tế để kiểm thêm đường kết nối.

**Vì sao không sửa một file là đủ?** Backend và migration sinh từ hai template; cùng một lỗi logic xuất hiện trên hai đường chuẩn bị truststore khác nhau.

**Em đã tìm ra nguyên nhân reboot worker chưa?** Chưa. Script không idempotent là nguyên nhân xác định của lỗi init, không phải nguyên nhân xác định của sự cố worker. Xem [hồ sơ 12](12-worker-notready-reposerver-restart.md).

[Danh mục buổi 11/12](BUOI-11-12-2026.md) · [Ôn phỏng vấn](PHONG-VAN.md) · [Danh mục đầy đủ](README.md)
