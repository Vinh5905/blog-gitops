# Nghiệm thu Blue-Green Analysis cho bốn Java service

**19/12/2026** · Ba backend đã nạp CORS mới qua GitOps #81–82. [Hồ sơ cutover](https://github.com/Vinh5905/blog-infra/blob/main/docs/cloudflare-security-dev.md) ghi hash, kết quả preflight và Blue về 0. [PR #83](github-webhook-dev.md) chỉ refresh Git, không tạo Green.

**Kết quả trên dev ngày 12/12/2026.** Cả bốn service đã triển khai Green thật, vượt qua kiểm tra Prometheus và smoke test preview, sau đó được promote thủ công. Riêng PostService đã thử thêm tình huống Green lỗi và xác nhận controller tự abort trước khi chuyển traffic.

## Tổng hợp bằng chứng triển khai

| Rollout | Active trước → sau | AnalysisRun do controller tạo | Lần đo đạt | PR |
|---|---|---|---|---|
| postservice | `779b785f69` → `77476489b4` | `postservice-77476489b4-11-pre` | 3/3 | [#36](https://github.com/Vinh5905/blog-gitops/pull/36) |
| userauthservice | `5995b996c7` → `5bd46b59b6` | `userauthservice-5bd46b59b6-11-pre` | 3/3 | [#41](https://github.com/Vinh5905/blog-gitops/pull/41) |
| commentservice | `5b4976bd5f` → `854f6f8bc8` | `commentservice-854f6f8bc8-11-pre` | 3/3 | [#42](https://github.com/Vinh5905/blog-gitops/pull/42) |
| api-gateway-server | `6dd7fd44d` → `79c9d6d54c` | `api-gateway-server-79c9d6d54c-8-pre` | 3/3 | [#43](https://github.com/Vinh5905/blog-gitops/pull/43) |

[PR #40](https://github.com/Vinh5905/blog-gitops/pull/40) mở rộng cấu hình analysis. Thay đổi strategy giữ nguyên Pod template nên chưa tạo Green. Tám lượt chạy độc lập sau đó xác nhận trên từng service rằng revision đang phục vụ trả ba mẫu `[1]` và revision giả trả `[0]`. Bốn kết quả Failed của nhóm này là ca âm tính có chủ đích. Chỉ các lượt có hậu tố `-pre` trong bảng trên mới là bằng chứng của đợt triển khai thành công.

### Trình tự nghiệm thu PR #41–43

1. Mỗi PR đổi `services.<tên>.restartTrigger` thành `analysis-001` cho một service duy nhất, giữ nguyên image digest. PR #43 bổ sung annotation có điều kiện cho Gateway. Khi thử lại, dùng giá trị mới cho service cần thử. Xóa annotation cũng làm thay đổi Pod template.
2. Sau khi Helm render gate đạt và PR được merge, đối chiếu SHA Argo CD với merge commit. Kiểm tra owner UID của AnalysisRun, namespace, service và revision khớp Green. Chờ ba lần đo thành công và trạng thái `BlueGreenPause`.
3. Kiểm tra hai Service và EndpointSlice. Active còn trỏ vào Blue, preview có một endpoint Ready đúng Green. Với UserAuth và Comment, gọi trực tiếp Service preview của đối tượng cần kiểm tra và Service active của các backend còn lại. Với Gateway, gửi toàn bộ luồng API qua Gateway preview.
4. Kiểm thử đăng ký, đăng nhập, tạo và đọc bài viết và bình luận, JWT sai trả 401, xóa dữ liệu của người khác trả 403. Dọn bài viết và bình luận thử. Các tài khoản thử vẫn còn trong database.
5. Kiểm tra lại selector trước khi promote. Chạy smoke test HTTPS sau mỗi lần chuyển traffic. Chờ ReplicaSet cũ có desired và current bằng 0 và ứng dụng Healthy trước khi triển khai service tiếp theo. Delay cấu hình là 180 giây.

**Đối chiếu cuối đợt.** Argo CD đồng bộ commit `605bc9c342da46f2cd7611aa9f7eda00f2da4225`, trạng thái Synced/Healthy. Cả năm pod ứng dụng đều 1/1 Running, 0 restart. Hai worker dùng 72% và 68% RAM tại lần đo cuối. Kết quả chỉ xác nhận các thời điểm kiểm thử. Chưa đo tính liên tục của traffic hoặc sức chịu tải tối đa.

## Bài thử abort riêng trên PostService

Argo Rollouts chặn revision 12 trước khi chuyển traffic. Blue vẫn phục vụ được qua HTTPS. Sau khi merge [PR #38](https://github.com/Vinh5905/blog-gitops/pull/38), Argo CD đồng bộ lại cấu hình tốt và Rollout trở về Healthy.

| Bài kiểm tra | Bằng chứng | Kết quả |
|---|---|---|
| AnalysisRun độc lập | Revision thật trả ba mẫu `[1]`, revision giả trả `[0]` | Cả hai đúng kỳ vọng |
| Revision 11 | Ba mẫu thành công, smoke preview đạt, người vận hành promote | Active đổi từ `779b785f69` sang `77476489b4` |
| Revision 12 | Green `6b87c69694` thất bại ngay lần đo đầu | Abort trước khi chuyển traffic |
| Khôi phục qua Git | Revert cấu hình thử lỗi, giữ nguyên analysis | Active và preview cùng là `77476489b4` |

## Thiết kế và phạm vi

[Backend](../charts/blogapp/templates/backend-rollouts.yaml) và [Gateway](../charts/blogapp/templates/api-gateway-rollout.yaml) dùng chung [Helm helper](../charts/blogapp/templates/_helpers.tpl). Trong [values dev](../environments/dev/values.yaml), bật `monitoring.enabled`, `monitoring.prePromotionAnalysis.enabled` và liệt kê bốn Java service trong `monitoring.prePromotionAnalysis.services`. Frontend Nginx nằm ngoài phạm vi này. `podTemplateHashValue: Latest` truyền hash Green vào [AnalysisTemplate](../charts/blogapp/templates/analysis-template.yaml). Nếu chỉ lọc theo service, target Blue khỏe có thể khiến phép kiểm tra đạt khi Green chưa có target.

```promql
min(up{namespace="blogapp-dev", endpoint="management", job="postservice",
       rollouts_pod_template_hash="77476489b4"}) or vector(0)
```

Ví dụ trên dùng hash của revision 11. Khi kiểm tra bản khác, thay bằng hash preview tại thời điểm chạy. Giá trị 1 nghĩa là mọi target khớp đang được scrape thành công. Giá trị 0 nghĩa là có target lỗi hoặc không tìm thấy target. Muốn phân biệt, chạy riêng selector `up{...}` và xem có series nào trả 0 hay không.

- Metric `revision-scrape-ready` đợi 30 giây, đo 3 lần cách nhau 30 giây. Mỗi lần cần đúng một giá trị bằng 1. Một mẫu thất bại vượt `failureLimit: 0`. Lỗi truy vấn có giới hạn riêng `consecutiveErrorLimit: 1`.
- `autoPromotionEnabled: false` giữ bước duyệt thủ công. Vẫn cần smoke test vì scrape không xác nhận logic API, số replica kỳ vọng, tỷ lệ 5xx hay độ trễ.
- Các mốc giờ đo bên dưới dùng UTC. Ngày nghiệm thu theo giờ Việt Nam (UTC+7).

## Kiểm tra trước triển khai

- Bản sao chart trong thư mục tạm: Helm lint/render app PASS và có đúng 1 AnalysisTemplate; config PASS và không render AnalysisTemplate. Các placeholder Argo `{{args.namespace}}`, `{{args.service}}`, `{{args.revision}}` được giữ nguyên sau Helm render.
- Query Prometheus thật, chỉ đọc, qua SSM command `2ff2fd90-3002-46c7-b978-d4653bd53ebd`: gateway 6dd7fd44d/UserAuth 5995b996c7/Post 779b785f69/Comment 5b4976bd5f đều trả 1; Post với revision không tồn tại trả 0. Không chỉnh metric, tạo fault hoặc phát tải trong batch này.

## Nghiệm thu sau khi merge PR #34

Argo CD đã đồng bộ template. Ngày 11/12/2026 theo UTC, `postservice-metrics-test-d288f` đạt Successful với ba mẫu [1] lúc 22:33:03, 22:33:33 và 22:34:03. Với revision không tồn tại, `postservice-metrics-test-gp4cb` đạt kết quả mong đợi là Failed sau 30 giây với [0] lúc 22:35:54. PostService vẫn Healthy và phục vụ revision `779b785f69`.

Script thử độc lập đã thay tham số trong query trước khi tạo AnalysisRun. Các lượt chạy độc lập chỉ kiểm tra template. Các bước dưới đây kiểm tra tác động thực tế lên Rollout.

## Kiểm tra tự động trước khi promote PostService

Argo Rollouts tạo `postservice-77476489b4-11-pre` với namespace `blogapp-dev`, service `postservice` và revision `77476489b4` trùng với preview selector. Metric `revision-scrape-ready` trả `[1]` lúc 22:54:30, 22:55:00 và 22:55:30 UTC ngày 11/12/2026. AnalysisRun kết thúc với trạng thái Successful.

Rollout vẫn Paused với active selector `779b785f69`. Đã xác nhận kiểm tra scrape tự động và điểm dừng chờ promote.

## Kết quả promote và thu hồi Blue

Smoke test đọc API qua Service preview đã đạt. Sau promote, PostService Healthy với một replica Ready, active và preview cùng trỏ tới `77476489b4`. ReplicaSet `779b785f69` đã giảm về 0/0/0. Argo CD báo Synced và Healthy. Pod còn lại có 0 lần restart. Cấu hình delay là 180 giây, output watch không có timestamp để đo chính xác thời gian thu hồi.

## Automatic abort sau PR #37

Revision 12 chỉ thay đổi danh sách endpoint Actuator trên Green. AnalysisRun `postservice-6b87c69694-12-pre` truy vấn đúng hash `6b87c69694` và trả `[0]` lúc 23:23:38 UTC ngày 11/12/2026. Một lần thất bại vượt `failureLimit: 0`. Rollout chuyển sang Degraded với `abort=true`. Query dùng `or vector(0)` nên riêng kết quả này chưa phân biệt được scrape lỗi với thiếu target.

Sau abort, Service active chọn Blue `77476489b4`. EndpointSlice có Pod `postservice-77476489b4-n2rgv` tại `172.20.36.184`, ready và serving. Blue có một replica Ready với 0 restart, Green đã về 0/0/0.

## HTTPS sau abort và khôi phục qua PR #38

Smoke test HTTPS đã PASS trên Blue sau abort, trước khi revert. Lần chạy đầu dừng ở bước JWT với curl exit 23. API trả HTTP 401 đúng kỳ vọng nhưng curl trên Windows không ghi được vào `/dev/null` khi Git Bash bật `MSYS_NO_PATHCONV=1`. Chạy lại trong subshell để giới hạn thay đổi biến môi trường. Script tạo dữ liệu thử trên dev, chỉ chạy khi cần nghiệm thu API.

```bash
cd /d/blog_app_microservices && (
  unset MSYS_NO_PATHCONV MSYS2_ARG_CONV_EXCL
  BLOG_URL=https://blogapp-dev.todicode.tech bash scripts/smoke-test.sh
)
```

[PR #38](https://github.com/Vinh5905/blog-gitops/pull/38) dùng commit `d389c6c` để hoàn tác merge `f7f5313` của [PR #37](https://github.com/Vinh5905/blog-gitops/pull/37). Diff chỉ gỡ giới hạn `MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE=health,info` trên PostService dev. Cấu hình analysis vẫn được giữ lại.

| Đối tượng sau đồng bộ | Quan sát |
|---|---|
| Argo CD `blogapp-dev` | Synced / Healthy / Succeeded |
| Rollout `postservice` | Healthy, trường abort không còn, active = preview = `77476489b4` |
| ReplicaSet tốt / lỗi | Desired, current, ready lần lượt là 1/1/1 và 0/0/0 |
| Pod `postservice-77476489b4-n2rgv` | Cùng tên và IP trước và sau revert, 1/1 Running, 0 restart |

**Điểm cần giải thích khi phỏng vấn.** Argo Rollouts đã chặn Green trước khi Service active chuyển sang revision lỗi. Người vận hành sau đó revert Git để loại bỏ cấu hình lỗi khỏi trạng thái mong muốn. Không cần promote lại Blue. Smoke test chứng minh API hoạt động tại thời điểm kiểm tra, chưa đủ để cam kết không có gián đoạn trong toàn bộ khoảng thử nghiệm.

## Lệnh đối chiếu trên control plane

Các lệnh sau chỉ đọc. Kiểm tra selector của Service thực tế cùng với trạng thái Rollout. Đối chiếu IP endpoint với IP pod Ready. Hash và tên AnalysisRun thay đổi theo lần triển khai.

```bash
k -n argocd get application blogapp-dev -o 'custom-columns=SYNC:.status.sync.status,HEALTH:.status.health.status,PHASE:.status.operationState.phase,REVISION:.status.sync.revision'
k -n blogapp-dev get rollout postservice -o 'custom-columns=PHASE:.status.phase,ABORT:.status.abort,ACTIVE:.status.blueGreen.activeSelector,PREVIEW:.status.blueGreen.previewSelector'
k -n blogapp-dev get svc postservice postservice-preview -o 'custom-columns=NAME:.metadata.name,HASH:.spec.selector.rollouts-pod-template-hash'
k -n blogapp-dev get endpointslices -l kubernetes.io/service-name=postservice -o wide
k -n blogapp-dev get rs,pods -l app=postservice -o wide
k -n blogapp-dev get analysisruns
k -n blogapp-dev get analysisrun postservice-6b87c69694-12-pre -o yaml
```

AnalysisRun cũ vẫn có thể hiển thị Failed sau khi hệ thống phục hồi. Xem hash, thời gian và trạng thái Rollout hiện tại trước khi quyết định xử lý. Nếu active bất ngờ trỏ vào revision lỗi hoặc không có endpoint Ready, dừng nghiệm thu và kiểm tra Service, Pod, sự kiện Rollout. Không dùng promote để bỏ qua lỗi.

## Kiểm tra lại bốn service

Đối chiếu trên control plane bằng các lệnh chỉ đọc sau. Các AnalysisRun lịch sử có thể đã được controller dọn theo chính sách lưu trữ.

```bash
k -n blogapp-dev get rollouts.argoproj.io -o 'custom-columns=NAME:.metadata.name,PHASE:.status.phase,ACTIVE:.status.blueGreen.activeSelector,PREVIEW:.status.blueGreen.previewSelector'
k -n blogapp-dev get analysisruns -l test-suite=java-scrape
for run in postservice-77476489b4-11-pre userauthservice-5bd46b59b6-11-pre commentservice-854f6f8bc8-11-pre api-gateway-server-79c9d6d54c-8-pre; do
  k -n blogapp-dev get analysisrun "$run" -o jsonpath='{.metadata.name}{" "}{.status.phase}{" "}{.spec.args}{" "}{.status.metricResults[0].measurements[*].value}{"\n"}'
done
```

## HPA và Blue-Green dưới tải

Ngày 12/12/2026, Gateway đã chuyển sang revision Green trong khi k6 chạy 10 VU. Xem [kết quả, lệnh kiểm tra và giới hạn nghiệm thu](gateway-hpa-bluegreen.md). Bước tiếp theo là kiểm tra khả năng cấp thêm worker bằng Cluster Autoscaler. Cần tính ngân sách kết nối MySQL trước khi mở rộng HPA sang backend.

## Ghi chú hạ tầng trước bài thử

PR #33 đã merge tại `aa66b9f3524ab2962a268027dfbde904d79e834b`. Baseline đọc 1–3 VU và availability alert FIRING/RESOLVED đã có bằng chứng; không phải capacity test hoặc nghiệm thu HPA.

Preflight chỉ đọc qua SSM command `2f313fc4-2613-4398-8523-b395f8688710`: control plane và hai worker Ready; BlogApp và platform-rollouts Synced/Healthy; năm Rollout Healthy, active=preview. Chưa có AnalysisTemplate/AnalysisRun trong namespace ứng dụng và không còn test NetworkPolicy. Controller Rollouts chạy hai replica, image `quay.io/argoproj/argo-rollouts:v1.10.2`. Snapshot tài nguyên worker 1a RAM 73%, worker 1b 60%; chưa đánh giá đủ capacity cho rollout blue-green mới.

RDS được kiểm chỉ đọc trong đúng account 947856326077/region ap-southeast-1: DB available, automated backup active, retention 1 ngày, encrypted, deletion protection bật. RestoreWindow trả EarliestTime `2026-12-10T22:10:51+00:00`, LatestTime `2026-12-11T22:10:51+00:00`; snapshot `rds:blogapp-dev-2026-12-10-20-28` available. Đây là trạng thái backup, chưa phải restore thành công hoặc RPO/RTO đã nghiệm thu. Chưa kiểm backup etcd/state/key trong batch này và chưa gây lỗi ứng dụng/DB.

Tham khảo: [Argo Rollouts analysis](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/), [Prometheus provider](https://argo-rollouts.readthedocs.io/en/stable/analysis/prometheus/).
