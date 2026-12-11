# Blue-green analysis: kiểm tra đúng service và revision

## Trạng thái ngày 12/12/2026

PR #33 đã merge tại `aa66b9f3524ab2962a268027dfbde904d79e834b`. Baseline đọc 1–3 VU và availability alert FIRING/RESOLVED đã có bằng chứng; không phải capacity test hoặc nghiệm thu HPA.

Preflight chỉ đọc qua SSM command `2f313fc4-2613-4398-8523-b395f8688710`: control plane và hai worker Ready; BlogApp và platform-rollouts Synced/Healthy; năm Rollout Healthy, active=preview. Chưa có AnalysisTemplate/AnalysisRun trong namespace ứng dụng và không còn test NetworkPolicy. Controller Rollouts chạy hai replica, image `quay.io/argoproj/argo-rollouts:v1.10.2`. Snapshot tài nguyên worker1a RAM73%,worker1b60%; chưa đánh giá đủ capacity cho rollout blue-green mới.

RDS được kiểm chỉ đọc trong đúng account947856326077/regionap-southeast-1: DB available, automated backup active, retention1ngày, encrypted, deletion protection bật. RestoreWindow trả EarliestTime `2026-12-10T22:10:51+00:00`, LatestTime `2026-12-11T22:10:51+00:00`; snapshot `rds:blogapp-dev-2026-12-10-20-28` available. Đây là trạng thái backup, chưa phải restore thành công hoặc RPO/RTO đã nghiệm thu. Chưa kiểm backup etcd/state/key trong batch này và chưa gây lỗi ứng dụng/DB.

## Bước đầu được đề xuất

File `charts/blogapp/templates/analysis-template.yaml` khai báo mẫu `blogapp-revision-metrics` trong namespace của Helm release. Chart chỉ tạo mẫu khi `chartMode=app` và `monitoring.enabled=true`. AppProject `blogapp-dev` đã cho phép loại tài nguyên này.

Các args: namespace mặc định từ Helm release; service và revision bắt buộc cung cấp lúc tạo AnalysisRun. Provider truy vấn Prometheus nội bộ với selector namespace/endpoint=management/job/rollouts_pod_template_hash, tránh lấy kết quả bản blue để đánh giá green.

Expression `min(up{...}) or vector(0)` trả1 khi các target được tìm thấy đều scrape thành công; trả0 nếu target được tìm thấy có lỗi hoặc không có target khớp. Dùng `min` có chủ đích: một target lỗi không được che bởi một target khỏe. Không suy ra số lượng target kỳ vọng hoặc mọi replica tồn tại chỉ từ expression này.

Template đề xuất đo3lần, interval30s, initialDelay30s, failureLimit0; successCondition yêu cầu đúng một giá trị bằng1. Với lịch đo bình thường, lần đầu sau30giây rồi thêm hai lần cách30giây. API/provider error không được chuyển thành kết quả thành công. Không gắn prePromotionAnalysis/postPromotionAnalysis vào Rollout ở bước đầu và không tạo AnalysisRun qua GitOps desired state. Chỉ tạo tài nguyên mẫu không tự chạy, promote, abort hay đổi traffic; sync Application vẫn tuân thủ các hook migration hiện có.

## Kiểm chứng đã làm trước khi đưa code

- Bản sao chart trong thư mục tạm: Helm lint/render app PASS và có đúng1AnalysisTemplate; config PASS và không render AnalysisTemplate. Các placeholder Argo `{{args.namespace}}`, `{{args.service}}`, `{{args.revision}}` được giữ nguyên sau Helm render.
- Query Prometheus thật, chỉ đọc, qua SSM command `2ff2fd90-3002-46c7-b978-d4653bd53ebd`: gateway6dd7fd44d/UserAuth5995b996c7/Post779b785f69/Comment5b4976bd5f đều trả1; Post với revision không tồn tại trả0. Không chỉnh metric, tạo fault hoặc phát tải trong batch này.
- Chưa deploy template, chưa có AnalysisRun được controller thực thi và chưa nghiệm thu success/failure của gate qua controller. Provider query PASS không thay cho các bước đó.

## Nghiệm thu sau khi merge PR #34

Argo CD đã đồng bộ template. Ngày 11/12/2026 theo UTC, `postservice-metrics-test-d288f` đạt Successful với ba mẫu [1] lúc 22:33:03, 22:33:33 và 22:34:03. Với revision không tồn tại, `postservice-metrics-test-gp4cb` đạt kết quả mong đợi là Failed sau 30 giây với [0] lúc 22:35:54. PostService vẫn Healthy và phục vụ revision `779b785f69`.

Script thử độc lập đã thay tham số trong query trước khi tạo AnalysisRun. Bước tiếp theo là thử riêng PostService với `prePromotionAnalysis` và `podTemplateHashValue: Latest`. Khi có bản Green mới, kiểm tra owner của AnalysisRun, hash trùng preview, kết quả đo và active selector trước khi promote. Thay đổi strategy đơn thuần không tạo bản Green mới. Chưa nghiệm thu việc tự động abort.

## Kế hoạch ban đầu

1. Helm lint và render đã đạt trên branch `feat/bluegreen-analysis`. So với chart ở `aa66b9f`, chế độ app thêm đúng một AnalysisTemplate, chế độ config giữ nguyên. Cả ba tham số Argo vẫn còn sau khi render. Tiếp theo là kiểm tra CI trên PR.
2. Sau merge/sync, kiểm AnalysisTemplate tồn tại rồi chạy AnalysisRun thủ công có tên duy nhất trên revision đang healthy; chạy trường hợp revision không tồn tại để chứng minh không thể PASS khi thiếu metrics. Standalone AnalysisRun không tự abort Rollout.
3. Bổ sung kiểm lỗi HTTP, latency, lưu lượng tối thiểu và đúng revision. Scrape thành công chưa chứng minh API đúng hoặc đủ traffic. Lượt đo phía client không được thay thế selector/guardrails của Prometheus analysis.
4. Gắn gate vào blue-green sau khi quyết định cách phát traffic preview và xử lý no-data/khởi động; giữ manual promotion. Kiểm capacity và backup cần thiết trước bài release lỗi, chứng minh abort giữ blue và Git revert hội tụ. Không dựa vào việc tạo AnalysisTemplate để ghi chặng này đã hoàn tất.
5. Sau đó mới HPA trên capacity sẵn có, rồi Cluster Autoscaler và restore drills theo kế hoạch.

Tham khảo: [Argo Rollouts analysis](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/), [Prometheus provider](https://argo-rollouts.readthedocs.io/en/stable/analysis/prometheus/).
