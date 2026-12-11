# 12. Worker mất heartbeat, repo-server restart và Metrics API mất khả dụng

- **Nhóm:** Kubernetes và AWS.
- **Trạng thái:** Đã khôi phục dịch vụ; nguyên nhân gốc và phòng ngừa lâu dài còn mở.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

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

SSM/Metrics API hồi phục; sau boot RAM available 2.5 Gi, disk 65%, inode 7%, bộ lọc kernel không có entry. Lần top tiếp theo 1a 70% RAM, 1b 24%. Repo-server mới ở 1b 2/2 Running, 0 restart; Tempo 1/1, PVC 10Gi Bound, Synced/Healthy. Chưa có bằng chứng đã sửa gốc. Worker 1a vẫn cordon ở mốc cuối của sự cố.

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
k -n argocd rollout status deployment/argocd-repo-server --timeout=180s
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

Cordon worker1a và rollout restart chuyển repo-server sang worker1b 10.10.11.6: Pod mới 2/2 Ready, EndpointSlice chỉ có endpoint mới ready=true. Tuy vậy application-controller còn 0/1 và argocd-server CrashLoop trên node1a nên sync Alloy vẫn bị ảnh hưởng. Trùng pending-run/status-run và phase Running xác nhận operation đã được nhận; lỗi ComparisonError cũ không đủ mô tả trạng thái mới.

Người vận hành reboot riêng worker1a, giữ cordon. Sau khi node Ready, graceful restart Redis/server và delete Pod application-controller chờ StatefulSet tạo lại; ba thành phần chuyển sang worker1b và Ready. Không force-delete StatefulSet Pod hoặc detach EBS. Operation Alloy tiếp tục đạt Synced/Healthy/Succeeded.

Infra PR #13, merge 73b618e5d91df30809f65449cdabdee2d3da7746, bổ sung CPU/memory requests, memory limits cho tám container và ScheduleAnyway topology spread dùng nhãn chung Argo CD trên bảy workload. Render chart10.17.1/Kubernetes1.36.6 đã kiểm; người vận hành áp dụng playbook50 và gửi bảy Pod mới Ready/không restart sau khoảng năm phút. Chưa có output kiểm toàn bộ live resource fields nên không thay thế kiểm tra đó bằng render evidence.

Sau phục hồi: worker1a available RAM1.5GiB, load0.21/0.34/0.39, b=0/wa=0 trong bốn mẫu mới; PSI memory0 và I/O gần0. Người vận hành uncordon và xác nhận ba node Ready. RAM worker1a/1b trước uncordon khoảng65%/52%. Topology mềm ưu tiên số Pod, không bảo đảm chia đều RAM, không tự di chuyển Pod đang chạy và không thay cho theo dõi I/O hoặc kiểm tái phát.

## Lỗi ứng dụng phát hiện sau phục hồi: truststore không chạy lại an toàn

Sau khi node đã Ready, ba backend vẫn không Ready. Describe Pod userauth ghi nhận init container rds-truststore CrashLoopBackOff, exit 1 và 39 lần restart. Log xác nhận:

~~~text
keytool error: java.lang.Exception: Certificate not imported, alias <rds-ca-1> already exists
~~~

Init container được thực thi lại nhưng truststore.p12 trong emptyDir còn nội dung. Script import vào cùng alias nên lỗi; trạng thái Unknown của container app cũ không đủ để kết luận node còn NotReady. Cần đọc trạng thái và log của từng container.

~~~bash
k -n blogapp-dev logs userauthservice-6b65fb64b8-pbq8q -c rds-truststore --previous --tail=60
k get nodes -o wide
k top nodes
~~~

Sửa ở cả charts/blogapp/templates/backend-rollouts.yaml và migration-jobs.yaml: ngay sau cd /var/run/blogapp-rds, chạy rm -f -- truststore.p12 rds-ca-*.pem rồi dựng lại từ CA nguồn /rds-ca/rds-ca.pem. Đây là các file sinh ra trong emptyDir; CA nguồn ở volume riêng. Kiểm chứng Docker bằng CA thật và UID 999/10001 đã tái hiện lỗi cũ, xác nhận bản sửa chạy lặp thành công và truststore có đủ ba certificate. Helm render xác nhận đủ sáu workload có bước dọn. Khôi phục trên cluster còn chờ deploy và kiểm tra thực tế.

Hai Job migration timeout tại bước kéo image là vấn đề riêng, chưa có bằng chứng do lỗi truststore hay thiếu tài nguyên. Không tăng deadline, xóa Job hoặc retry liên tục để thay cho kiểm tra tiến độ tải image trên node.

Cập nhật kết quả: PR GitOps #25 đã merge tại 4b195589e580f116a0979f48c9657eb7475f897d. Cả ba migration Job Complete; init Post mới import đủ ba certificate. Sau kiểm preview, smoke API trực tiếp backend và smoke qua gateway preview, người vận hành promote đủ năm service và xác nhận Healthy/Ready=1, Application Synced/Healthy. Khôi phục dịch vụ đã có bằng chứng; thử init chạy lặp trên cluster, kiểm HTTPS và nguyên nhân gốc tải image chậm vẫn cần phân biệt với các bước đã đạt.

Cập nhật tiếp: người vận hành đã xác nhận smoke HTTP/API qua domain HTTPS PASS. Thử restart lặp trên cluster và điều tra nguyên nhân tải image chậm vẫn mở; hiện chưa có bằng chứng để kết luận chúng đã được xử lý triệt để.

**Ba mốc cần nhớ:** truy dependency xuống node → recovery có kiểm soát → xác minh phục hồi, giữ root cause mở.

## Bằng chứng / nơi đối chiếu

Output người vận hành 04/12/2026: NodeStatusUnknown, repo-server probes/restarts, EC2 checks, số liệu sau boot và Tempo Ready; xem thêm file 13.

[Quay lại danh mục](README.md)
