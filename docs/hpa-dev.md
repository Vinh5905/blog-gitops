# Nghiệm thu HPA cho API Gateway trên dev

**Đạt ngày 12/12/2026.** Với 10 người dùng ảo (VU), HPA tăng Gateway từ 1 lên 2 replica rồi giảm về 1. Argo CD báo Synced/Healthy khi quan sát ở cả hai mức. Revision active giữ nguyên `79c9d6d54c`. Đây là thử nghiệm autoscaling trên một revision ổn định. Chưa thử promote Blue-Green dưới tải hay xác định công suất tối đa.

## Thiết kế và quyền quản lý replica

[PR #45](https://github.com/Vinh5905/blog-gitops/pull/45) được merge tại `3bce834`. [CI](https://github.com/Vinh5905/blog-gitops/actions/runs/48910281286) kiểm tra Helm, [test HPA](../ci/test-hpa.py) và Checkov. Các tệp liên quan:

- [HPA](../charts/blogapp/templates/hpa.yaml) dùng autoscaling/v2, nhắm tới Rollout `argoproj.io/v1alpha1` tên `api-gateway-server` trong namespace `blogapp-dev`. [Values dev](../environments/dev/values.yaml) giới hạn 1–2 replica. Cửa sổ ổn định khi tăng là 0 giây, khi giảm là 180 giây.
- [Gateway](../charts/blogapp/templates/api-gateway-rollout.yaml) yêu cầu 100m CPU mỗi pod. Mục tiêu 60% tương ứng trung bình khoảng 60m mỗi pod. HPA lấy CPU qua Metrics Server và cập nhật Rollout qua `/scale`. Argo Rollouts quản lý ReplicaSet. Prometheus ghi nhận trạng thái HPA qua kube-state-metrics.
- Trước khi merge, đã kiểm tra diff và áp dụng [AppProject](../projects/blogapp-dev.yml) cho phép HorizontalPodAutoscaler và [Application](../environments/dev/app-application.yaml) bỏ qua `/spec/replicas` riêng cho Gateway. `RespectIgnoreDifferences=true` giữ số replica của tài nguyên đã tồn tại khi sync. Các Rollout khác vẫn do Git quản lý số replica.

## Kết quả k6 qua HTTPS

| VU / 3 phút | HTTP requests | Request/s | Trung bình | P95 | HTTP lỗi |
|---|---:|---:|---:|---:|---:|
| 1 | 482 | 2,67 | 41,56 ms | 49,25 ms | 0 |
| 3 | 1.427 | 7,88 | 46,37 ms | 60,32 ms | 0 |
| 10 | 4.769 | 26,28 | 45,20 ms | 65,97 ms | 0 |

Hai mức đầu lấy từ [baseline](k6-dev-baseline.md). Lượt 10 VU hoàn tất 1.589 vòng lặp, 0 vòng bị ngắt, 4.767/4.767 checks đạt, exit code 0. Hai request bổ sung thuộc setup. P95 phía client lần lượt là 71,74 ms cho user, 62,43 ms cho posts và 62,40 ms cho comments. Đây là luồng đọc, không đại diện cho tải ghi.

## Timeline ngày 12/12/2026

| Giờ Việt Nam (UTC+7) | Bằng chứng |
|---|---|
| ~08:18:36 | Bắt đầu k6, ước tính từ giờ kết thúc và thời gian chạy 181,4 giây |
| 08:19:11 | Event SuccessfulRescale lên 2 vì CPU vượt mục tiêu |
| 08:20:00 | Prometheus ghi nhận CPU 145% so với request, current 2 và Ready 1 |
| 08:20:30 | Hai pod Ready |
| 08:21:37 | k6 kết thúc |
| 08:24:10 | CPU 7%, current/desired 2/2, AbleToScale có reason ScaleDownStabilized |
| 08:24:56 | Event SuccessfulRescale về 1 vì mọi metric dưới mục tiêu |
| 08:25:15 | CPU 2%, Rollout 1/1 Available, pod còn lại 0 restart, Argo CD Synced/Healthy |

HPA giữ khuyến nghị cao nhất trong cửa sổ giảm tải. Khoảng 199 giây từ khi k6 kết thúc đến khi giảm replica gồm cả thời gian thu thập và đánh giá lại metrics. Cửa sổ này độc lập với `scaleDownDelaySeconds` của Blue-Green.

## Chạy lại

Trên control plane, mở cửa sổ theo dõi trước khi tạo tải:

```bash
k -n blogapp-dev get hpa api-gateway-server -w
```

Trong Git Bash tại repo, dùng tài khoản thử dev đã có và đảm bảo có bài viết đọc được. Không commit thông tin đăng nhập.

```bash
(
  read -rp 'Username: ' K6_USERNAME
  read -rsp 'Password: ' K6_PASSWORD
  printf '\n'
  export K6_USERNAME K6_PASSWORD
  export BASE_URL=https://dev.blogapp.todicode.tech
  k6 run --vus 10 --duration 3m tests/k6/blogapp-read.js
)
```

Kiểm tra cả trong và sau khi chạy. Ghi lại Events trước khi hết hạn. Dừng phát tải nếu xuất hiện lỗi kéo dài, pod restart hoặc node báo MemoryPressure.

```bash
k -n blogapp-dev describe hpa api-gateway-server
k -n blogapp-dev get rollout api-gateway-server
k -n blogapp-dev get pods -l app=api-gateway-server -o wide
k -n blogapp-dev top pods -l app=api-gateway-server
k top nodes
k -n argocd get application blogapp-dev
```

Tiêu chí đạt gồm hai sự kiện tăng và giảm đúng nguyên nhân, hai pod từng Ready, k6 đạt thresholds, revision giữ nguyên và Argo CD vẫn đồng bộ. Nếu CPU không vượt ngưỡng, ghi nhận chưa tái hiện được scale-out. Nếu CPU hiển thị unknown, kiểm tra `k get apiservice v1beta1.metrics.k8s.io`, CPU requests và Conditions của HPA.

## Dashboard đề xuất trên Grafana

Tạo dashboard riêng `BlogApp / Gateway HPA - Dev`, nguồn Prometheus, truy vấn Range, refresh 15 giây. Xem lại 08:17–08:27 giờ Việt Nam (01:17–01:27 UTC) ngày 12/12/2026 khi dữ liệu còn trong retention. Các truy vấn dưới đây đã được đối chiếu trên dev. Thời điểm Prometheus quan sát được thay đổi có thể trễ hơn Kubernetes Events.

### 1. Gateway replicas

Time series, đường bậc thang, Min 0, Decimals 0. Tạo ba query riêng theo thứ tự Current, Desired và Ready.

```promql
kube_horizontalpodautoscaler_status_current_replicas{namespace="blogapp-dev",horizontalpodautoscaler="api-gateway-server"}
```

```promql
kube_horizontalpodautoscaler_status_desired_replicas{namespace="blogapp-dev",horizontalpodautoscaler="api-gateway-server"}
```

```promql
sum(kube_pod_status_ready{namespace="blogapp-dev",pod=~"api-gateway-server-.*",condition="true"})
```

Ready tính cả pod preview khi tồn tại hai revision. Current và Desired có thể trùng nhau. Bật tooltip All để đối chiếu từng giá trị.

### 2. HPA CPU utilization vs target

Time series, Percent (0–100), Min 0, để trống Max. Hai query theo thứ tự CPU utilization và Target. Không nhân 100 vì metric đã ở đơn vị phần trăm. Đỉnh 145% là tỷ lệ so với request, không phải mức sử dụng toàn node.

```promql
kube_horizontalpodautoscaler_status_target_metric{namespace="blogapp-dev",horizontalpodautoscaler="api-gateway-server",metric_name="cpu",metric_target_type="utilization"}
```

```promql
kube_horizontalpodautoscaler_spec_target_metric{namespace="blogapp-dev",horizontalpodautoscaler="api-gateway-server",metric_name="cpu",metric_target_type="utilization"}
```

### 3. Gateway request rate

Time series, requests/sec. Trung bình trượt hai phút đạt đỉnh khoảng 26,82 req/s trong lần đo. Giá trị này có thể khác trung bình toàn lượt k6.

```promql
sum(rate(http_server_requests_seconds_count{namespace="blogapp-dev",application="api-gateway-server",uri!~"/actuator.*"}[2m]))
```

### 4. HPA conditions

State timeline, legend `{{condition}}`, ánh xạ 1 thành True và 0 thành False. AbleToScale và ScalingActive thường là True. ScalingLimited có thể là True khi chạm giới hạn. Dùng describe để đọc reason cụ thể.

```promql
kube_horizontalpodautoscaler_status_condition{namespace="blogapp-dev",horizontalpodautoscaler="api-gateway-server",status="true"}
```

Sau khi kiểm tra giao diện, export Classic JSON, giữ UID riêng và datasource Prometheus. Tham khảo [quy trình dashboard GitOps](blogapp-dashboard.md). Dashboard này chưa được provision qua GitOps.
