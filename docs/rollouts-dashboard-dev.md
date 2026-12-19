# 9.8 — Argo Rollouts Dashboard cho BlogApp dev

**19/12/2026** · Mở [Dashboard](https://rollouts-dev.todicode.tech/rollouts/) sau Access. Kiểm active qua https://blogapp-dev.todicode.tech và kiểm Green qua Service preview. Địa chỉ trong lần revert cũ chỉ là bằng chứng lịch sử.

## Phạm vi

Chart argo-rollouts 2.43.11, server v1.10.2. Đây là hướng dẫn triển khai và nghiệm thu. Render thành công chưa xác nhận quyền thực tế trên cluster.

- [Application](../platform/applications/dev/platform-rollouts-dev.yml) chạy Dashboard ở argo-rollouts, mặc định xem blogapp-dev. Role và RoleBinding đặt trong blogapp-dev. Không cấp ClusterRoleBinding cho Dashboard.
- [AppProject](../projects/rollouts-dev.yml) cho phép thêm đích blogapp-dev và các loại Service, Role, RoleBinding. Allowlist áp dụng cho cả hai đích. Review mọi thay đổi Application, đặc biệt extraObjects.
- Với BlueGreenPause do controller tạo, [Promote](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/pkg/kubectl-argo-rollouts/cmd/promote/promote.go) xóa pauseConditions. [Abort](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/pkg/kubectl-argo-rollouts/cmd/abort/abort.go) đặt status.abort. Nếu spec.paused=true, cần xử lý qua GitOps vì Dashboard không được patch spec.
- RBAC giới hạn patch rollouts/status theo năm tên. Quyền này có thể cho phép Retry, Promote Full hoặc sửa status khác. Không dùng Promote Full để bỏ qua Analysis. Nếu cần giới hạn theo trường, phải thêm admission policy. Mọi người dùng Dashboard chia sẻ một ServiceAccount.
- Cloudflare Access chỉ bảo vệ đường qua Tunnel. NetworkPolicy giới hạn kết nối từ Pod khác tới Dashboard theo namespace và nhãn nguồn. Giữ dashboard trên ClusterIP.

## Thứ tự triển khai

1. Review và chạy CI. Trước khi merge Application tự đồng bộ, áp dụng riêng AppProject từ commit đã duyệt bằng quy trình bootstrap ở control plane. Kiểm tra context kubernetes-admin@blogapp-dev. Nếu tách PR, cập nhật AppProject trước.
2. Sau sync, chạy từng lệnh trong SSM với hàm k trỏ tới admin.conf. Xác nhận Application Synced Healthy, Service port 3100 và Pod Ready.

~~~sh
k -n argocd get application platform-rollouts-dev
~~~

~~~sh
k -n argo-rollouts get deployment,svc argo-rollouts-dashboard
~~~

3. Kiểm tra quyền hiệu lực. Kết quả cần đúng cho mọi dòng. Các lệnh chỉ kiểm tra quyền.

~~~sh
(
  set -eu
  sa=system:serviceaccount:argo-rollouts:argo-rollouts-dashboard
  check_access() {
    expected=$1
    shift
    actual=$(k auth can-i --as="$sa" "$@" || true)
    printf '%s expected=%s actual=%s\n' "$*" "$expected" "$actual"
    test "$actual" = "$expected"
  }
  for app in api-gateway-server blog-client commentservice postservice userauthservice; do
    check_access yes patch "rollouts.argoproj.io/$app" --subresource=status -n blogapp-dev
    check_access no patch "rollouts.argoproj.io/$app" -n blogapp-dev
  done
  check_access no patch rollouts.argoproj.io/other --subresource=status -n blogapp-dev
  check_access no patch rollouts.argoproj.io/postservice --subresource=status -n monitoring
  check_access no list rollouts.argoproj.io --all-namespaces
  check_access no get secrets -n blogapp-dev
  check_access no patch deployments.apps -n blogapp-dev
)
~~~

4. Xác nhận policy bên dưới trước khi công bố. Tạo Access Application riêng rollouts-dev.todicode.tech, Google, danh sách người vận hành, TOTP 8 giờ. Sau đó tạo route HTTP tới http://argo-rollouts-dashboard.argo-rollouts.svc.cluster.local:3100 trên blogapp-dev-dashboards. Bật Protect with Access, team todicode, đúng AUD của rollouts-dev. Thử ẩn danh, email ngoài danh sách và email hợp lệ. Kiểm tra hiển thị 5 Rollout.
5. Dùng hai revision dev có kiểm soát. Thử Abort trước cutover, xác nhận active không đổi, smoke HTTPS và revert Git. Với revision khác, chỉ Promote thường sau AnalysisRun Successful đúng hash và smoke Green PASS. Kiểm tra active selector, smoke HTTPS, Blue về 0 sau thời gian chờ và Argo CD Healthy. Không thử trên bản phát hành đang phục vụ nếu chưa có kế hoạch hoàn nguyên.
6. Khi thu hồi, gỡ route, thu hồi RoleBinding Dashboard và kiểm tra lại quyền. Revert Git, dọn đúng tài nguyên Dashboard còn dư sau sync vì prune tắt. Không xóa controller, CRD hoặc namespace.

## 9.8.13 — NetworkPolicy cho Dashboard

Cập nhật AppProject từ commit đã review trước merge. Sau sync, kiểm tra cả hai controller và Dashboard vẫn Ready. Đối chiếu selector với nhãn Pod thật.

~~~sh
k -n argo-rollouts describe networkpolicy rollouts-dashboard-from-cloudflared
~~~

~~~sh
k -n argo-rollouts get pods --show-labels
~~~

~~~sh
k -n cloudflare-tunnel get pods --show-labels
~~~

Thử GET http://argo-rollouts-dashboard.argo-rollouts.svc.cluster.local:3100/rollouts/api/v1/namespace bằng các Pod tạm không gắn token ServiceAccount. Kiểm tra DNS và kết nối trước khi áp dụng để loại trừ lỗi DNS, image hoặc egress. Không dùng port-forward hay request từ node để kết luận Pod bị chặn.

| Namespace nguồn | Nhãn app.kubernetes.io/name | Kỳ vọng sau sync |
|---|---|---|
| cloudflare-tunnel | cloudflared | HTTP 200, namespace blogapp-dev |
| cloudflare-tunnel | probe | Chặn kết nối |
| blogapp-dev | cloudflared | Chặn kết nối |
| blogapp-dev | probe | Chặn kết nối |

Xóa các Pod thử sau khi chạy. HTTP 403 vẫn chứng tỏ đã có phản hồi HTTP. Kiểm tra lại từ trình duyệt qua Access sau khi tạo route.

Hai selector trong cùng một phần tử from phải cùng khớp. Giới hạn quyền tạo Pod và sửa nhãn trong cloudflare-tunnel. Những policy khác có thể cho phép thêm nguồn. Policy này không hạn chế egress, lưu lượng từ node sở tại hay quyền quản trị Kubernetes. Khi gặp lỗi, giữ route đóng, kiểm tra nhãn, cổng, Calico và các policy khác. Prune đang tắt nên revert Git có thể để lại policy trên cluster.

## 9.8.21 — Manual Abort và phục hồi PostService qua Git

Ngày 18/12/2026, giờ UTC, namespace `blogapp-dev`. [PR #71](https://github.com/Vinh5905/blog-gitops/pull/71) (`8340bfb`) chỉ đổi `services.postservice.restartTrigger` từ `pressure-recheck-001` sang `dashboard-abort-001`. Image và migration giữ nguyên. Mục tiêu là thử quyết định dừng phát hành sau khi kiểm tra tự động đã đạt.

| UTC | Bằng chứng |
|---|---|
| 09:44:39 | Green `555f575c86` revision 5 tăng từ 0 lên 1. Blue `65c7db46b` revision 4 vẫn active. |
| 09:45:05–09:46:35 | AnalysisRun `postservice-555f575c86-5-pre` Successful, metric `revision-scrape-ready` trả về 1 cả 3 lần. Rollout vào BlueGreenPause. Preview có readiness và liveness UP, JWT sai trả HTTP 401. |
| 09:55:39 | Người vận hành chọn Abort trên [Dashboard](https://rollouts-dev.todicode.tech/rollouts/). Rollout Degraded, `status.abort=true`. Argo CD Synced vì Git vẫn yêu cầu template Green. |
| 09:56:09 | Green về 0 sau 30 giây. Preview vẫn chọn Green nên có thể không có endpoint. Service active chỉ có Blue Ready. Smoke HTTPS đạt sau Abort, Prometheus ghi nhận request API trên Blue. |
| 10:02:45 | Argo CD đang đồng bộ [PR #72](https://github.com/Vinh5905/blog-gitops/pull/72) (`d227fc3`). Ba Job PreSync migration đều Complete. |
| 10:02:46 | Revision 6 dùng lại ReplicaSet Blue. Chỉ Service preview đổi selector về `65c7db46b`. |
| 10:03:01 | Cờ abort đã mất, PostService Healthy, Blue 1/1, Green 0/0. Endpoint active vẫn là `postservice-65c7db46b-n55xs`, 0 restart. Argo CD báo Succeeded cho blogapp-dev, 16/16 ứng dụng Synced và Healthy. |

**Kết quả đạt.** Smoke HTTPS tại https://dev.blogapp.todicode.tech đạt sau revert, gồm đăng nhập, bài viết, bình luận, JWT sai và quyền sở hữu. Script dọn bài viết và bình luận, giữ hai tài khoản thử. Các lần kiểm tra không đo liên tục từng request nên chưa đủ để khẳng định không có gián đoạn nào.

### Cách lặp lại và xử lý khi chưa phục hồi

1. Đối chiếu context dev, hash và AnalysisRun đúng lần phát hành. Chỉ thử Abort khi Green đã Ready, đã kiểm tra preview và đang dừng trước Promote. Nếu active đã đổi, dừng bài thử và đánh giá rollback sau cutover riêng.
2. Chọn PostService rồi Abort. Kiểm tra các lệnh dưới đây trước và sau revert. AnalysisRun giữ kết quả Successful vì quyết định Abort đến sau khi phép đo kết thúc. Ca này khác với [Abort do metric thất bại](bluegreen-analysis.md).
3. Xác minh Blue còn endpoint Ready và Green về 0. Không dùng thời gian giữ Blue sau Promote để suy ra thời gian dọn Green sau Abort.
4. Kiểm tra tương thích schema và diff trước khi revert. Trong bài này dùng `git revert -m 1 --no-edit 8340bfb` trên nhánh mới từ main vì #71 là merge commit và parent thứ nhất là main. Không chạy lại lệnh cho bài đã hoàn tất. Commit revert `8753f6c` khôi phục đúng cây Git `a56f96d`. Chờ CI xanh rồi merge qua PR. Tránh Retry vì sẽ thử lại bản vừa hủy.
5. Nếu vẫn Degraded, đối chiếu SHA, operation và Job PreSync trước khi xem event Rollout. Không sửa tay selector hoặc xóa ReplicaSet. Chạy lại smoke HTTPS sau khi hai selector cùng trỏ bản ổn định.

```bash
kubectl config current-context
```

```bash
kubectl -n blogapp-dev describe rollout postservice
```

```bash
kubectl -n blogapp-dev get rs,pods -l app=postservice -o wide
```

```bash
kubectl -n blogapp-dev get svc postservice postservice-preview -o wide
```

```bash
kubectl -n blogapp-dev get endpointslices -l kubernetes.io/service-name=postservice -o wide
```

```bash
kubectl -n argocd get application blogapp-dev -o 'custom-columns=SHA:.status.sync.revision,SYNC:.status.sync.status,HEALTH:.status.health.status,OP:.status.operationState.phase'
```
