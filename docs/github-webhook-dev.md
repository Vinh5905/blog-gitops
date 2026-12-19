# Nghiệm thu GitHub Webhook trên dev

## Xác nhận trên main sau PR #83

Ngày 19/12/2026 lúc 16:07:20 UTC+7, GitHub merge [PR #83](https://github.com/Vinh5905/blog-gitops/pull/83) sau khi [CI](https://github.com/Vinh5905/blog-gitops/actions/runs/50468757639) đạt. Lúc 16:07:23, server ghi `revision: main, touchedHead: true` và `refreshing app from webhook` cho `blogapp-dev`. Không kích hoạt refresh thủ công.

- `status.reconciledAt` là `2026-12-19T09:07:23Z` và `status.sync.revision` trùng SHA merge `ee24e97a2f9955440b8d9d73745ac5b92e79453f`.
- `operationState.finishedAt` vẫn là `06:57:23 UTC` cùng ngày. PR chỉ đổi tài liệu, nên không có lần sync workload mới. Năm hash giữ nguyên. Cả 16 Application Synced và Healthy.
- Khoảng ba giây là chênh lệch giữa giờ commit và refresh trong lần này. Chưa có delivery ID hoặc mã HTTP từ giao diện quản trị GitHub.

## Phép thử độc lập trước merge

**19/12/2026 · Đạt từ push đến refresh.** GitHub gửi push thật từ repo `Vinh5905/blog-gitops`. Argo CD nhận đúng nhánh và đối chiếu đúng SHA mà không cần bấm Refresh. Nhánh thử không triển khai workload.

## Cấu hình đang dùng

GitHub → HTTPS `webhook-dev.todicode.tech` → Tunnel `blogapp-dev-dashboards` → cloudflared → `http://argocd-server.argocd.svc.cluster.local:80/api/webhook`.

- Trong [Webhooks của repo](https://github.com/Vinh5905/blog-gitops/settings/hooks), dùng URL `https://webhook-dev.todicode.tech/api/webhook`, JSON, sự kiện push và xác minh TLS. Giữ một webhook hoạt động cho URL này.
- Route trên Tunnel khớp đúng `^/api/webhook$`. Dashboard `argocd-dev.todicode.tech` vẫn qua Access. [Infra #31](https://github.com/Vinh5905/blog-infra/pull/31) đã bỏ Ingress cũ. Không cần mở lại ALB.
- GitHub và trường `webhook.github.secret` trong Secret `argocd/argocd-secret` dùng chung khóa HMAC. Khóa được cấu hình trực tiếp trên cluster. Khi dựng lại cluster, kiểm tra trường này và đồng bộ khóa ở cả hai bên trước khi công bố route. Không lưu giá trị, chữ ký hoặc payload vào Git hay log demo.
- Webhook yêu cầu so sánh lại Git. [Chính sách sync](platform-auto-sync.md) quyết định bước tiếp theo. Polling vẫn chạy. Lúc 09:04 UTC, 11/16 Application bật tự đồng bộ. Năm app thủ công là `blogapp-dev-config`, `platform-cloudflared-dev`, `platform-loki-dev`, `platform-monitoring-dev` và `platform-tempo-dev`. Promote vẫn thủ công.

## Bằng chứng

Qua HTTPS, thử payload mô phỏng có chữ ký sai nhận 400. Ping và push ký đúng nhận 200. Các đường dẫn `/`, `/login` và `/api/webhook/` trả 404. Đây là các phép thử riêng với sự kiện GitHub thật dưới đây.

Nhánh `test/webhook-e2e-20261219-0901` và Application `webhook-e2e-20261219-0901` dùng riêng cho phép thử. Application chỉ đọc thư mục docs, không có resource hay auto-sync. Commit thử giữ nguyên cây file.

| Giờ Việt Nam (UTC+7) | Quan sát |
|---|---|
| 16:01:48 | Application tạm Synced và Healthy tại `e550af6a059d6dd5a231b4210781df1c4fe556f5`. |
| 16:01:56 | Lệnh push kết thúc. GitHub trả về SHA nhánh `6ee9de5b0ff7d53e59584a8e226445eccb37880f`. |
| 16:02:01 | Server nhận push và yêu cầu refresh. Trường `reconciledAt` là `2026-12-19T09:02:01Z`, revision khớp đủ 40 ký tự, Synced và Healthy. |

~~~text
Received push event repo: https://github.com/Vinh5905/blog-gitops, revision: test/webhook-e2e-20261219-0901, touchedHead: false
refreshing app from webhook ... application=webhook-e2e-20261219-0901 project=blogapp-dev
~~~

Khoảng 5 giây tính từ khi lệnh push kết thúc đến lúc refresh theo hai đồng hồ. Đây là một quan sát đơn lẻ. Không có quyền đọc Recent Deliveries (HTTP 404 từ API quản trị), nên chưa ghi nhận delivery ID hay mã phản hồi cho push thật. Đã xóa Application và nhánh thử. Main giữ nguyên, 16/16 Application Synced và Healthy, 5/5 Rollout Healthy.

## Kiểm tra lại sau merge

Ghi SHA merge từ GitHub và giờ UTC. Trên control plane dev, kiểm tra context trước khi đọc log. Không bấm Refresh hay ép sync trong lúc đo.

~~~bash
(
  set -eu
  kdev() { sudo kubectl --kubeconfig=/etc/kubernetes/admin.conf "$@"; }
  test "$(kdev config current-context)" = kubernetes-admin@blogapp-dev
  kdev -n argocd logs deploy/argocd-server --since=10m |
    grep -E 'Received push event repo: https://github.com/Vinh5905/blog-gitops, revision: main,|refreshing app from webhook.*application=blogapp-dev '
  kdev -n argocd get app blogapp-dev -o 'custom-columns=SHA:.status.sync.revision,REFRESH:.status.reconciledAt,SYNC:.status.sync.status,HEALTH:.status.health.status,LAST_OP:.status.operationState.finishedAt'
  kdev -n blogapp-dev get rollouts.argoproj.io
)
~~~

Đối chiếu sự kiện main, refresh đúng Application và SHA merge. Với PR chỉ sửa tài liệu, lần sync gần nhất có thể giữ nguyên vì manifest không đổi. Muốn chứng minh triển khai Green cần thêm bằng chứng PreSync, ReplicaSet, AnalysisRun và quyết định Promote.

## Xử lý sự cố và hoàn nguyên

- Không thấy sự kiện thì nhờ quản trị viên xem Recent Deliveries, kiểm tra URL, DNS, Tunnel và thời gian. Khi dev tắt, kiểm tra lại revision sau khi bật.
- HTTP 403 tại edge thì đối chiếu Ray ID. Đã gặp mã 1010 với client Python mặc định. Không tắt WAF toàn zone.
- HTTP 400 kèm lỗi HMAC thì kiểm tra khóa cả hai đầu và content type, sau đó redeliver. Không tắt kiểm tra chữ ký.
- Để ngừng webhook, bỏ Active trên GitHub, gỡ riêng route và DNS webhook nếu cần, giữ Access của dashboard và polling. Kiểm tra revision sau một chu kỳ đối chiếu.
