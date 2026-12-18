# 9.8 — Argo Rollouts Dashboard cho BlogApp dev

## Phạm vi

Chart argo-rollouts 2.43.11, server v1.10.2. Đây là hướng dẫn triển khai và nghiệm thu. Render thành công chưa xác nhận quyền thực tế trên cluster.

- [Application](../platform/applications/dev/platform-rollouts-dev.yml) chạy Dashboard ở argo-rollouts, mặc định xem blogapp-dev. Role và RoleBinding đặt trong blogapp-dev. Không cấp ClusterRoleBinding cho Dashboard.
- [AppProject](../projects/rollouts-dev.yml) cho phép thêm đích blogapp-dev và các loại Service, Role, RoleBinding. Allowlist áp dụng cho cả hai đích. Review mọi thay đổi Application, đặc biệt extraObjects.
- Với BlueGreenPause do controller tạo, [Promote](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/pkg/kubectl-argo-rollouts/cmd/promote/promote.go) xóa pauseConditions. [Abort](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/pkg/kubectl-argo-rollouts/cmd/abort/abort.go) đặt status.abort. Nếu spec.paused=true, cần xử lý qua GitOps vì Dashboard không được patch spec.
- RBAC giới hạn patch rollouts/status theo năm tên. Quyền này có thể cho phép Retry, Promote Full hoặc sửa status khác. Không dùng Promote Full để bỏ qua Analysis. Nếu cần giới hạn theo trường, phải thêm admission policy. Mọi người dùng Dashboard chia sẻ một ServiceAccount.
- Cloudflare Access chỉ bảo vệ đường qua Tunnel. Hạn chế đường truy cập nội bộ bằng NetworkPolicy sau khi kiểm tra CNI, nhãn connector và nguồn probe. Giữ dashboard trên ClusterIP.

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

4. Tạo Access Application riêng rollouts-dev.todicode.tech, Google, danh sách người vận hành, TOTP 8 giờ. Sau đó tạo route HTTP tới http://argo-rollouts-dashboard.argo-rollouts.svc.cluster.local:3100 trên blogapp-dev-dashboards. Bật Protect with Access, team todicode, đúng AUD của rollouts-dev. Thử ẩn danh, email ngoài danh sách và email hợp lệ. Kiểm tra hiển thị 5 Rollout.
5. Dùng hai revision dev có kiểm soát. Thử Abort trước cutover, xác nhận active không đổi, smoke HTTPS và revert Git. Với revision khác, chỉ Promote thường sau AnalysisRun Successful đúng hash và smoke Green PASS. Kiểm tra active selector, smoke HTTPS, Blue về 0 sau thời gian chờ và Argo CD Healthy. Không thử trên bản phát hành đang phục vụ nếu chưa có kế hoạch hoàn nguyên.
6. Khi thu hồi, gỡ route, thu hồi RoleBinding Dashboard và kiểm tra lại quyền. Revert Git, dọn đúng tài nguyên Dashboard còn dư sau sync vì prune tắt. Không xóa controller, CRD hoặc namespace.
