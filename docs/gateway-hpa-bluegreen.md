# Nghiệm thu HPA và Blue-Green cho API Gateway

Để đo lại ở bước 11, dùng [kịch bản k6](k6-dev-baseline.md) và ghi thời điểm HPA tăng replica. Muốn chứng minh HPA kích hoạt [Cluster Autoscaler](cluster-autoscaler.md), cần đối chiếu Pod Pending do thiếu tài nguyên với sự kiện tăng worker trong cùng lần chạy.

**PASS trên dev ngày 12/12/2026.** Trong 15 phút chạy k6 qua HTTPS, Gateway chuyển sang revision mới và k6 ghi nhận 0 HTTP failure trên 24.257 request. Sau khi tải kết thúc, HPA tự giảm về một replica. Kết quả chỉ áp dụng cho tải đọc đã thử trên hai worker.

## Cấu hình và cách đọc dashboard

- HPA quản lý `spec.replicas` của Rollout `api-gateway-server` trong `blogapp-dev`. Giới hạn 1–2 replica, CPU mục tiêu 60% so với request và cửa sổ ổn định khi giảm tải 180 giây. Argo CD bỏ qua trường replicas của riêng Gateway khi đồng bộ với `RespectIgnoreDifferences=true`.
- [PR #47](https://github.com/Vinh5905/blog-gitops/pull/47) đặt `previewReplicaCount: 1`. [PR #48](https://github.com/Vinh5905/blog-gitops/pull/48) đổi `restartTrigger` thành `hpa-bluegreen-001` ở commit merge `8cf73f6`. Không cần build image mới để thử thay đổi Pod template.
- Trên [dashboard Gateway HPA](../platform/manifests/dev/monitoring/blogapp-gateway-hpa.json), Current và Desired lấy từ HPA. Ready pods đếm cả hai revision. Khi promote, Green tăng lên đủ số replica mong muốn trước khi nhận traffic. Rollouts giữ Blue thêm 180 giây sau chuyển traffic. Bộ đếm này độc lập với cửa sổ giảm tải của HPA.

## Diễn biến quan sát được

Giờ Việt Nam (UTC+7). Blue là `79c9d6d54c`, Green là `7d9c7c4448`. Bảng ghi số pod Ready ở từng mốc ổn định.

| Mốc | Blue | Green | Bằng chứng |
|---|---:|---:|---|
| Trước tải | 1 | 0 | HPA khoảng 3% CPU |
| Tăng tải | 2 | 0 | SuccessfulRescale lên 2, mỗi worker có một pod |
| Chờ duyệt | 2 | 1 | AnalysisRun thành công, BlueGreenPause, Service preview có một endpoint Ready |
| 09:29:19 | 2 | 2 | SwitchService sang Green, hai endpoint Ready. Prometheus sau đó ghi nhận khoảng 13,5 request/s mỗi pod Green |
| 09:31:35 | 2 | 2 | k6 kết thúc trước hạn thu hồi Blue |
| Sau hạn 09:32:19 | 0 | 2 | ReplicaSet Blue về 0, cả hai pod Green không restart |
| Sau ổn định | 0 | 1 | SuccessfulRescale về 1, một endpoint Ready, Argo CD Synced/Healthy |

AnalysisRun `api-gateway-server-7d9c7c4448-9-pre` nhận đúng revision Green. Metric `revision-scrape-ready` trả về `[1]` ở cả ba lần đo lúc 09:25:23, 09:25:53 và 09:26:23. Bài này xác nhận Prometheus scrape được Green. Trước khi promote, smoke test riêng qua Service preview đã kiểm tra đăng ký, đăng nhập, đọc/ghi bài và bình luận, JWT sai trả 401, xóa tài nguyên của người khác trả 403. Frontend được kiểm tra riêng. Đã dọn bài và bình luận, còn hai tài khoản thử.

## Kết quả k6 và giới hạn

Chạy [script đọc](../tests/k6/blogapp-read.js) theo [hướng dẫn tài khoản test](k6-dev-baseline.md) với `k6 run --vus 10 --duration 15m tests/k6/blogapp-read.js`. Giữ PR tạo revision chưa merge cho đến khi hai pod Blue Ready. Không xuất setup data chứa JWT.

| Chỉ số | Kết quả |
|---|---:|
| Iteration hoàn thành / gián đoạn | 8.085 / 0 |
| Request đọc / tổng cộng | 24.255 / 24.257 |
| HTTP failure | 0 |
| Tốc độ trung bình | 26,91 request/s |
| p95 tổng | 49,51 ms |
| p95 user / posts / comments | 53,32 / 46,94 / 48,15 ms |

Pod Green thứ hai có một startup probe bị từ chối kết nối trước khi Ready, không restart. Worker 1a từng đạt 86% RAM, chưa ghi nhận MemoryPressure khi kiểm tra. CPU HPA có lúc vượt 100% vì mẫu số là CPU request. Lần chạy này chưa xác định tải tối đa, chưa thử tự tăng worker và không bảo đảm mọi lần deploy đều không lỗi.

## Kiểm tra lại trên control plane

Dùng hàm `k` trỏ tới cluster dev. Chạy trước và sau mỗi lần chuyển traffic. Ở lần thử mới, đối chiếu revision và tên AnalysisRun thực tế thay vì dùng lại hash cũ.

```bash
k -n blogapp-dev get hpa api-gateway-server
k -n blogapp-dev describe hpa api-gateway-server
k -n blogapp-dev get rollout api-gateway-server \
  -o 'custom-columns=PHASE:.status.phase,ACTIVE:.status.blueGreen.activeSelector,PREVIEW:.status.blueGreen.previewSelector'
k -n blogapp-dev get rs,pods -l app=api-gateway-server -o wide
k -n blogapp-dev get endpointslices \
  -l 'kubernetes.io/service-name in (api-gateway-server,api-gateway-server-preview)' -o wide
k -n blogapp-dev get analysisruns --sort-by=.metadata.creationTimestamp \
  -o 'custom-columns=NAME:.metadata.name,PHASE:.status.phase,ARGS:.spec.args[*].value,VALUES:.status.metricResults[*].measurements[*].value'
k -n argocd get application blogapp-dev
k top nodes
```

Nếu AnalysisRun không thành công, smoke test lỗi hoặc Service trỏ sai revision, giữ traffic trên Blue và điều tra trước khi promote. Nếu xuất hiện MemoryPressure, restart liên tục hoặc 5xx kéo dài, dừng tải và kiểm tra sự kiện của node và pod. Theo dõi đến khi Blue về 0 và HPA ổn định, kể cả khi k6 đã kết thúc.
