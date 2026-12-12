# Nghiệm thu Cluster Autoscaler trên dev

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
  BLOG_URL=https://dev.blogapp.todicode.tech bash scripts/smoke-test.sh
)
```

**Exit code 0.** Frontend, đăng ký và đăng nhập hai người dùng, tạo và đọc bài viết cùng bình luận đều đạt. JWT sai trả 401. Người dùng thứ hai nhận 403 khi thử xóa bài và bình luận của chủ sở hữu. Chủ sở hữu dọn dữ liệu thành công.

Bài test xác nhận luồng HTTPS sau khi cụm ổn định. Chưa đo tỷ lệ lỗi liên tục trong lúc drain hoặc khả năng chịu tải tối đa của hai worker.
