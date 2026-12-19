# Runbook phát hành Blue-Green trên dev

Phạm vi là dev có quy trình kiểm duyệt trước cutover. Người phụ trách source xác nhận CI và digest. Người vận hành kiểm GitOps, người được giao Promote quyết định chuyển traffic. Ghi SHA và giờ UTC ở mỗi điểm dừng.

## 1. Chốt phiên bản

- Từ [CI nguồn](https://github.com/Vinh5905/blog_app_microservices/blob/main/.github/workflows/backend-ci.yml), lấy SHA, kết quả test và scan, job publish, digest, PR GitOps. Xác nhận job thực sự chạy với module có thay đổi.
- So [release values](../environments/dev/release-values.yaml) với PR. Kiểm năm app và ba Flyway. Module giữ nguyên có thể dùng SHA cũ. Nếu schema mới không tương thích Blue, dừng để tách migration.
- Nếu thay config, review diff và sync `blogapp-dev-config` trước khi phát hành Pod phụ thuộc. Xem [chính sách](platform-auto-sync.md). Kiểm [webhook](github-webhook-dev.md) và revision sau merge.

## 2. Xác định đúng Green

~~~bash
kubectl config current-context
~~~

Xác nhận đúng dev trước khi đọc tiếp. Đổi tên Rollout theo PR.

~~~bash
R=postservice
kubectl -n argocd get applications.argoproj.io
kubectl -n blogapp-dev get jobs
kubectl -n blogapp-dev get rollout "$R" -o jsonpath='{.status.stableRS}{" / "}{.status.currentPodHash}{" / "}{.status.phase}{"\n"}'
kubectl -n blogapp-dev get rs,pods -L rollouts-pod-template-hash
kubectl -n blogapp-dev get svc -o custom-columns='NAME:.metadata.name,SELECTOR:.spec.selector'
kubectl -n blogapp-dev get endpointslices
kubectl -n blogapp-dev get analysisruns.argoproj.io --sort-by=.metadata.creationTimestamp
~~~

Đối chiếu PreSync của lần sync mới, không dùng Job cũ làm bằng chứng. Active phải còn trỏ Blue, preview chọn hash mới và có endpoint Ready. Chọn AnalysisRun theo hash, owner và thời gian. Xem [bài kiểm preview](bluegreen-analysis.md). Nếu template không thay đổi, xác nhận không có Green trước khi kết luận rollout bị kẹt.

## 3. Quyết định và hoàn nguyên

| Điều kiện | Thao tác | Xác minh |
|---|---|---|
| Green Ready, preview đúng chức năng, analysis bắt buộc Successful, đang chờ duyệt | Người phụ trách nhấn Promote trên [Dashboard](rollouts-dashboard-dev.md) | Active chọn hash mới, endpoint Ready, Blue về 0 sau thời gian chờ |
| Preview sai hoặc analysis lỗi | Dừng Promote, kiểm controller đã abort chưa, Abort nếu cần | Blue còn nhận traffic, Green về 0. Revert thay đổi release qua PR |
| Lỗi sau cutover | Soát tương thích schema, mở PR phục hồi digest tốt gần nhất | Theo dõi lại từ bước 2, xác nhận active sau phục hồi |

Đóng release khi HTTPS trang chủ và luồng nghiệp vụ đạt, tỷ lệ lỗi ổn định, Argo CD đúng revision và Healthy/Synced. Ghi hash trước/sau, AnalysisRun, người duyệt và liên kết bằng chứng. Không patch selector thủ công.
