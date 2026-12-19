# Nghiệm thu Cluster Autoscaler trên dev

**Mốc 19/12/2026.** Hai worker Ready là trạng thái đối chiếu trong [bước 11.1](https://github.com/Vinh5905/blog-infra/blob/main/docs/final-acceptance-dev.md). Khi thử lại, ghi riêng số worker và số replica [Gateway](gateway-hpa-bluegreen.md) để phân biệt hai cơ chế mở rộng.

**PASS ngày 12/12/2026.** Cụm đã tăng từ 2 lên 3 worker khi thử tải rồi tự giảm về 2 sau khi bỏ workload thử. Control plane nằm ngoài hai Auto Scaling Group (ASG). Bằng chứng chi tiết dưới đây tập trung vào lần scale-in sau [PR #51](https://github.com/Vinh5905/blog-gitops/pull/51).

## Cấu hình đã triển khai

[Application Argo CD](../platform/applications/dev/platform-cluster-autoscaler-dev.yml) dùng chart 9.61.0. Controller chạy image v1.36.2. Mỗi AZ có một ASG với min 1, max 2.

- `scale-down-enabled=true` cho phép tự thu hồi worker.
- `scale-down-delay-after-add=10m` đặt thời gian chờ sau khi tăng node.
- `scale-down-unneeded-time=5m` yêu cầu node liên tục được đánh giá là dư thừa trong 5 phút.
- `scale-down-utilization-threshold=0.5` dùng tỷ lệ tài nguyên được yêu cầu trên allocatable. Controller còn kiểm tra khả năng xếp lại pod. Không thể suy ra quyết định này chỉ từ RAM trong `kubectl top`.

## Dấu vết vận hành theo giờ Việt Nam

| Mốc | Bằng chứng |
|---|---|
| 10:58:51 | ASG 1b khởi chạy worker thứ hai, tổng số worker lên 3. |
| 11:15:51 | Controller chọn 10.10.11.251, memory requests khoảng 14,87%. |
| Khoảng 11:20:51 | Lần drain đầu di chuyển chính pod Autoscaler sang 10.10.11.202. ASG 1b vẫn có desired 2. |
| 11:21:40 | Controller mới bắt đầu tính lại thời gian unneeded. |
| 11:26:45–46 | Sự kiện ScaleDownEmpty. CloudTrail ghi nhận role blogapp-dev-cluster-autoscaler gọi TerminateInstanceInAutoScalingGroup với shouldDecrementDesiredCapacity=true. |
| Sau khi ELB drain xong | ASG báo Successful, EC2 i-0979a0a27302a7cc7 chuyển sang terminated, node biến mất khỏi Kubernetes. |

Xem [hồ sơ 46](troubleshooting/46-autoscaler-self-eviction.md) để phân biệt thời gian chờ của controller và AWS.

## Kiểm tra sau thu hồi

| AZ | Desired trước → sau | Worker còn lại | Trạng thái |
|---|---|---|---|
| ap-southeast-1a | 1 → 1 | 10.10.10.229 | Ready, InService, Healthy |
| ap-southeast-1b | 2 → 1 | 10.10.11.202 | Ready, InService, Healthy |

Cả 5 Rollout đều có 1/1 replica available. Không có pod Pending. Alloy và Node Exporter đều 3/3 do chạy cả trên control plane. Argo CD báo Synced và Healthy cho BlogApp, monitoring và Autoscaler. Worker 1a dùng khoảng 80% RAM tại lần đo cuối, cần đo lại khi chạy Blue-Green.

Trên control plane, dùng hàm k đã cấu hình quyền đọc cluster dev.

```sh
k get nodes -L topology.kubernetes.io/zone
k get pods -A --field-selector=status.phase=Pending
k -n monitoring get ds
k -n blogapp-dev get rollouts.argoproj.io
k -n argocd get application blogapp-dev platform-monitoring-dev platform-cluster-autoscaler-dev
k top nodes
```

## Smoke test HTTPS sau scale-in

Chạy từ Git Bash trong repo blog_app_microservices. Mỗi lần chạy tạo hai tài khoản dev. Script xóa bài viết và bình luận thử, giữ lại tài khoản.

```bash
(
  unset MSYS_NO_PATHCONV MSYS2_ARG_CONV_EXCL
  BLOG_URL=https://blogapp-dev.todicode.tech bash scripts/smoke-test.sh
)
```

**Exit code 0.** Frontend, đăng ký và đăng nhập hai người dùng, tạo và đọc bài viết cùng bình luận đều đạt. JWT sai trả 401. Người dùng thứ hai nhận 403 khi thử xóa bài và bình luận của chủ sở hữu. Chủ sở hữu dọn dữ liệu thành công.

Bài test xác nhận luồng HTTPS sau khi cụm ổn định. Chưa đo tỷ lệ lỗi liên tục trong lúc drain hoặc khả năng chịu tải tối đa của hai worker.

## Scale-in sau khi bật lại dev ngày 18/12/2026

Mốc GitOps gốc là `2adc705`. Tình huống này xảy ra khi bật lại cụm. Đây là một lần scale-out vì Loki Pending, độc lập với bài thử HPA. Control plane không tính vào số worker.

### Vì sao có ba worker dù CPU thấp?

| Worker | AZ | RAM sử dụng lúc đầu | RAM requests lúc đầu |
| --- | --- | ---: | ---: |
| .177 | 1a | 2965 MiB | 3664 MiB (98%) |
| .41 | 1a | 785 MiB | 552 MiB (14%) |
| .233 | 1b | 1839 MiB | 1448 MiB (39%) |

- Lúc worker gia nhập cụm, các replica của Traefik, Argo Rollouts và EBS CSI controller cùng nằm trên .177. Scheduler dùng requests để xếp pod. Loki yêu cầu 256 MiB nhưng .177 chỉ còn khoảng 48 MiB allocatable chưa được đặt trước.
- PV của Loki thuộc 1a. Dù .233 còn RAM, scheduler không thể dùng ổ đó ở 1b. Event của Loki có cả `Insufficient memory` và xung đột node affinity của PV. Autoscaler tăng ASG 1a từ 1 lên 2.
- Khi xem xét thu hồi .41, Autoscaler ghi `cannot be removed: pod with local storage present: loki-0`. Phải xử lý cả chỗ trống ở 1a lẫn điều kiện eviction.
- Xem `kubectl describe node` để đọc requests, `kubectl top nodes` để xem lượng dùng thực tế, `kubectl describe pod` để biết lý do Pending. ReplicaSet thay thế pod bị evict. Scheduler không tự chuyển pod đang chạy chỉ vì một node mới vừa Ready.

### Can thiệp trên cụm dev

1. Kiểm tra PDB, pod cùng controller, requests, AZ, PVC và sức chứa node đích. Tạm cordon hai worker 1a để pod thay thế đi sang 1b. Cordon vẫn để pod đang chạy tiếp tục phục vụ. Có trap uncordon cả hai khi thoát. Không chạy đồng thời với rollout.
2. Dùng Eviction API với UID precondition, lần lượt một EBS CSI controller, Prometheus Operator, Metrics Server, một Argo Rollouts controller và một Traefik. Chờ từng pod thay thế Ready trước khi tiếp tục. Hai thành phần singleton có thể gián đoạn ngắn. PDB của EBS CSI cho phép một disruption. Nếu API trả 429, chờ và kiểm tra PDB, không ép xóa.
3. Uncordon cả hai worker 1a. Requests của .177 giảm 520 MiB xuống 3144 MiB. Ba cặp controller/proxy đã trải trên hai AZ.
4. Đối chiếu pod thực tế với chart. PVC `storage-loki-0` gắn tại `/var/loki`, volume `temp` là emptyDir ở `/tmp`. Container không có sh nên kiểm tra đúng UID pod trên worker, thư mục tạm có 0 file tại thời điểm kiểm tra. Chỉ đánh dấu `cluster-autoscaler.kubernetes.io/safe-to-evict-local-volumes: "temp"` trên pod hiện tại. Khi đổi phiên bản phải kiểm tra lại đường dẫn, WAL, index, cache và dữ liệu tạm trước khi cho phép eviction.
5. Giữ `skip-nodes-with-local-storage=true`, không hạ giới hạn ASG, không xóa PVC. Lúc 07:48:46 giờ Việt Nam, Autoscaler mô phỏng thành công và đánh dấu .41 là ứng viên. Khoảng chờ đánh giá lại node từng bị loại và khoảng 5 phút unneeded là hai giai đoạn riêng.

### Nghiệm thu trên cụm trước khi merge thay đổi GitOps

- 07:53:47 Autoscaler ghi `Scale-down: removing node` cho .41 với loki-0 và Calico Typha. 07:54:27 log xác nhận drain hoàn tất. Cảnh báo chờ detach khi chuyển PVC RWO tự hết sau khoảng 18 giây và có sự kiện SuccessfulAttachVolume. Không force-detach.
- 07:55:49 Loki Ready trên .177. Truy vấn theo timestamp nano giây `1797554494474659871` đọc lại đúng mốc cũ, truy vấn sau 07:55:40 có bản ghi mới. Không lưu nội dung log.
- 08:00:31 mỗi ASG còn một worker InService. Kiểm tra sau đó xác nhận EC2 .41 terminated, hai ASG min/desired/max 1/1/2, hai worker Ready và 5 VolumeAttachment true. Mỗi cặp EBS CSI controller, Traefik và Rollouts controller có một replica ở mỗi AZ.
- .177 dùng 2924 MiB (78%), requests 3400 MiB (91%). .233 dùng 2302 MiB (62%), requests 1968 MiB (53%). Năm Rollout Healthy. Các mẫu HTTPS trang chủ trả 200, chưa chạy smoke ghi dữ liệu hoặc xác nhận không gián đoạn giữa các mẫu.

### Cấu hình GitOps và giới hạn

- Traefik, EBS CSI controller và Argo Rollouts controller dùng spread theo zone, maxSkew 1 và ScheduleAnyway. Selector phải khớp nhãn của từng Deployment đã render. Metrics Server và Prometheus Operator ưu tiên 1b để dành chỗ cho ba PVC ở 1a. Loki khai báo ngoại lệ cho riêng temp trên pod template.
- Đây là ưu tiên mềm. Nếu chỉ một AZ Ready lúc khởi động, pod vẫn có thể dồn về một phía. Các pod đang chạy không tự tái cân bằng. Không đảm bảo luôn chỉ có hai worker. Giữ khả năng scale-out cho tải cao và Blue-Green.
- Loki có một replica. Khi chuyển node có thể gián đoạn truy vấn và thu thập log. Kiểm tra bản ghi cũ và log mới sau khi chuyển. Việc tìm được một bản ghi không chứng minh không mất log.
- Chạy tại repo root với Helm, Python, PyYAML và mạng tới các chart repo. Lệnh render sáu chart theo phiên bản trong Application, không kết nối cluster.

```bash
python ci/test-dev-placement.py
```

- Sau merge, kiểm tra platform-root-dev đã nhận SHA mới. Ingress, storage, rollouts và metrics có automated. Monitoring và Loki cần review diff và sync từng Application thủ công. Chỉ sync Loki khi ổ đã gắn ổn định và có thể chấp nhận restart. Theo dõi rollout của từng controller và PDB. Không bật prune hàng loạt.
- Nghiệm thu lần bật dev kế tiếp bằng cách ghi thời gian từng worker Ready, vị trí replica, requests, sự kiện Pending và số worker sau thời gian ổn định. Tách kết quả đó khỏi lần di chuyển thủ công này.
- Hoàn nguyên bằng revert PR, chờ root sync và sync lại các Application thủ công đã thay đổi. Nếu pod gốc vẫn tồn tại, có thể gỡ annotation tạm bằng `kubectl -n monitoring annotate pod loki-0 cluster-autoscaler.kubernetes.io/safe-to-evict-local-volumes-`. Việc gỡ annotation không hủy được một lần terminate đã bắt đầu. Giữ worker đủ dung lượng trong AZ của PVC.


### Sau PR #58 ngày 18/12/2026

Lúc 08:47 giờ Việt Nam, root đã nhận 5dcd4d3. Sync có chọn lọc Deployment Prometheus Operator rồi StatefulSet Loki, không prune. Cả hai Application Synced/Healthy. Pod Loki mới nhận ngoại lệ temp, giữ nguyên PVC, đọc lại log trước restart và nhận log mới. Prometheus và Alertmanager Ready, bốn job Java có up=1 khi lấy max theo job.

Sau rolling update, cả hai Traefik và cả hai Rollouts controller đều ở 1b dù cấu hình mềm đã render đúng. Tạm cordon worker 1b và dùng policy/v1 Eviction cho một Rollouts controller, đợi Ready trên 1a rồi làm tương tự với một Traefik. Uncordon 1b. Lúc 08:50 mỗi cặp nằm trên hai AZ, Traefik có hai endpoint và HTTPS trang chủ trả 200. Đây là kết quả can thiệp thủ công.

Cấu hình tiếp theo cho riêng hai Deployment này dùng DoNotSchedule với maxSkew 1, matchLabelKeys theo pod-template-hash để tính riêng từng ReplicaSet và nodeTaintsPolicy Honor. Khi có hai AZ đủ điều kiện, hai pod cùng revision phải chia đều lúc xếp lịch. Nếu AZ còn thiếu pod được tính nhưng hết tài nguyên, replica có thể Pending. Khi chỉ một AZ được tính, minDomains mặc định 1 vẫn cho phép hai replica cùng AZ. Scheduler không tự dời pod khi AZ thứ hai quay lại. Kiểm tra sau rollout và sau khi bật lại dev. Nếu bị kẹt, kiểm tra FailedScheduling, taint, requests và ASG trước khi revert riêng thay đổi này.
