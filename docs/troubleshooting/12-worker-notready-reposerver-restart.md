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

Cấu hình requests/placement lâu dài phải sửa ở repo infra sở hữu Argo CD rồi review/deploy. Chưa có bản vá đó được nghiệm thu trong hồ sơ này.

## Vấn đáp sâu: tách phục hồi dịch vụ khỏi nguyên nhân gốc

**Em biết chắc điều gì?** Worker mất heartbeat, repo-server nhiều lần bị restart vì liveness probe thất bại, đường SSM không phản hồi bình thường và application không gọi được dependency repo-server. Những bằng chứng này không chứng minh kernel OOM.

**EC2 checks OK có nghĩa gì?** Chúng cung cấp tín hiệu ở lớp hạ tầng/instance nhưng không phải health check của kubelet hay Argo CD. Vì vậy em đối chiếu thêm node conditions, leases, Pod state và API dependency.

**Memory limits 218% có phải đã dùng gấp đôi RAM?** Không. Đó là tổng limits cấu hình, không phải usage. Nhiều Pod còn không có requests/limits nên scheduler cũng không có đủ tín hiệu từ các workload đó. RAM sau reboot không chứng minh trạng thái RAM trước reboot.

**Cordon khác drain thế nào?** Cordon chặn scheduling Pod thường mới, không di chuyển Pod đang chạy. Drain chủ động eviction và liên quan PDB, emptyDir, StatefulSet/PVC; không dùng drain hoặc force-detach máy đang chập chờn theo phỏng đoán.

**Tại sao restart Deployment chuyển được repo-server?** 1a đang cordon, 1b phù hợp và đủ điều kiện scheduling, nên Pod thay thế được đặt ở 1b. Đây là kết quả đã quan sát, không phải bảo đảm rollout restart luôn chọn AZ khác.

**Bản sửa lâu dài đã có chưa?** Chưa nghiệm thu. Cần đo tài nguyên, requests hợp lý, phân bố workload, kiểm journal/runtime và theo dõi tái phát. Không nói “em sửa triệt để bằng reboot” hay “em đã có HA hoàn chỉnh”.

**Ba mốc cần nhớ:** truy dependency xuống node → recovery có kiểm soát → xác minh phục hồi, giữ root cause mở.

## Bằng chứng / nơi đối chiếu

Output người vận hành 04/12/2026: NodeStatusUnknown, repo-server probes/restarts, EC2 checks, số liệu sau boot và Tempo Ready; xem thêm file 13.

[Quay lại danh mục](README.md)
