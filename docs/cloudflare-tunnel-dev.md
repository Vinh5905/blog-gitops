# Cloudflare Tunnel cho dashboard dev

## Điểm truy cập ngày 19/12/2026

Ba dashboard dùng Access qua Tunnel `blogapp-dev-dashboards`. [Argo CD](https://argocd-dev.todicode.tech), [Grafana](https://grafana-dev.todicode.tech) và [Rollouts](https://rollouts-dev.todicode.tech/rollouts/) có audience riêng. Phiên chưa xác thực được chuyển tới Access. Sau Access, Argo CD và Grafana vẫn yêu cầu quyền trong ứng dụng. [Rollouts Dashboard](rollouts-dashboard-dev.md) thao tác bằng ServiceAccount trong phạm vi được cấp.

Route thứ tư dành cho [GitHub Webhook](github-webhook-dev.md), chỉ khớp `^/api/webhook$` trên `webhook-dev.todicode.tech`. Giữ Prometheus và Alertmanager nội bộ. Các bước dựng ban đầu bên dưới là nhật ký, tránh tạo trùng route hoặc thay khóa khi chỉ cần kiểm tra.

## 9.9 — Nghiệm thu ngày 18/12/2026

Cụm dev tại mốc GitOps `d227fc3`. Connector cloudflared 1/1 Ready, 0 restart tại thời điểm kiểm tra. Cả 16 Application Synced và Healthy. Một Pod connector vẫn là điểm gián đoạn khi Pod bị thay thế.

| Hostname | Bằng chứng truy cập | Giới hạn phân quyền |
|---|---|---|
| argocd-dev.todicode.tech | Đã mở Applications. Log Access có Allowed và Blocked. | Không thấy accounts.* hay cấu hình OIDC/Dex trong argocd-cm. policy.csv và policy.default trống, không có role AppProject. Chưa thử Viewer bị từ chối Sync. |
| grafana-dev.todicode.tech | Đã xem Gateway HPA. Log có Allowed. | Organization users chỉ hiển thị một Admin. Chưa có bằng chứng Viewer hoặc log Blocked cho email ngoài nhóm. |
| rollouts-dev.todicode.tech | Đã xem PostService revision 6. Log có Allowed và Blocked. [Manual Abort và phục hồi](rollouts-dashboard-dev.md#9821--manual-abort-và-phục-hồi-postservice-qua-git). | Route vận hành dùng chung ServiceAccount. Chỉ cấp Access cho operator. |

### Phiên và danh tính

- Kiểm tra từng hostname bằng HTTPS không cookie, không theo redirect. Cả ba trả 302 tới đường dẫn đăng nhập tương ứng trên todicode.cloudflareaccess.com. Kiểm tra cả đích redirect để tránh nhầm với trang đăng nhập nội bộ.
- Trong Chrome đã đăng nhập, mở đường dẫn đăng xuất cấp team theo [hướng dẫn Cloudflare](https://developers.cloudflare.com/cloudflare-one/access-controls/access-settings/session-management/). Thao tác ảnh hưởng các ứng dụng Access của người thử. Cloudflare báo đăng xuất thành công. Sau khoảng chờ, tải lại bỏ cache từng tab cũ. Cả ba chuyển tới màn hình chọn tài khoản Google. Không dùng nội dung cũ còn hiển thị trên tab làm bằng chứng phiên còn hiệu lực.
- Đây là ca người dùng tự đăng xuất toàn team, chưa thử quản trị viên thu hồi từ xa. Phiên nội bộ Grafana và Argo CD có thể vẫn còn sau khi qua Access lần nữa. Không lưu cookie, URL callback, email hoặc mã MFA trong hồ sơ.

### Quyền thực tế và phần còn mở

RoleBinding trong blogapp-dev trỏ tới argo-rollouts-dashboard thuộc argo-rollouts. Role cấp patch rollouts/status cho năm tên ứng dụng. Kiểm tra can-i với postservice cho kết quả sau.

| Namespace | patch rollouts | patch rollouts/status |
|---|---|---|
| blogapp-dev | no | yes |
| monitoring | no | no |

RBAC giới hạn theo subresource, không giới hạn từng trường status hay phân biệt người dùng trình duyệt. Không thêm Viewer vào route operator. Nếu cần Viewer, triển khai riêng Dashboard chỉ đọc với ServiceAccount không có patch và policy Access riêng.

Để đóng các ca còn thiếu, dùng danh tính thử được duyệt. Kiểm tra Viewer Argo CD xem được ứng dụng nhưng không được sync, Grafana Viewer xem được Overview và HPA nhưng không lưu sửa dashboard. Kiểm tra tài khoản ngoài nhóm bị chặn trên Grafana và đối chiếu log. Không coi kết quả kiểm tra phiên ẩn danh là bằng chứng phân quyền. Nếu truy cập ngoài dự kiến, đóng route liên quan và dùng SSM trong lúc điều tra.

## Lịch sử chuẩn bị ngày 13/12/2026

Ngày 13/12/2026, người vận hành xác nhận đã lưu token mã hóa. Đã chuẩn bị manifest và script nạp Secret, chưa deploy connector hoặc công bố route. Access Application Argo CD đã được người vận hành lưu, chưa kiểm thử MFA và hai email qua dashboard. Nhánh triển khai là `feat/cloudflare-tunnel`; xem GitHub và tiến độ infra để xác minh merge, CI và runtime.

## Lưu token trên Mac

Tunnel dự kiến có tên `blogapp-dev-dashboards`. Tại màn hình Docker của Cloudflare, sao chép riêng chuỗi sau `--token`. Từ Terminal trên Mac chạy các lệnh sau.

```sh
cd /Users/hoangvinh/Developer/blog-gitops
python3 scripts/encrypt-cloudflared-token.py
```

Dán token vào lời nhắc ẩn rồi nhấn Enter. Script chỉ đọc public age recipient từ `.sops.yaml` và gửi Secret qua stdin cho SOPS. Token rõ không được ghi xuống file hoặc đưa vào tham số lệnh. Kết quả nằm ở `secrets/dev/cloudflared-token.enc.yaml`, mode 0600, với trường token được mã hóa. Script không apply lên cluster hoặc ghi đè file có sẵn.

Namespace dự kiến là `cloudflare-tunnel`, Secret là `cloudflared-token`, key là `token`. Thư mục `secrets/dev` hiện chưa được Application Argo CD nào đồng bộ. Cần triển khai cơ chế giải mã và Deployment trong bước tiếp theo. Chỉ có file mã hóa chưa tạo được kết nối Tunnel.

Nếu báo `sops is required`, kiểm tra `command -v sops`. Nếu báo `Run directly in an interactive terminal`, chạy trực tiếp bằng Terminal, không pipe token từ echo. Nếu báo file đã tồn tại, giữ file và xem xét rotation riêng. Không xóa hoặc ghi đè chỉ để chạy lại.

Chưa dùng khóa age riêng để giải mã trong bước này. Cần kiểm chứng khả năng giải mã bằng quy trình được phép trước khi triển khai. Không gửi token hoặc file đã giải mã vào chat. Không chạy lệnh Docker trên Mac để thay cho connector trong Kubernetes.

## Cấu hình chuẩn bị trong GitOps

- `projects/cloudflare-tunnel-dev.yml` chỉ cho Application quản lý Deployment và ServiceAccount trong namespace `cloudflare-tunnel`, cùng quyền tạo Namespace cho CreateNamespace. AppProject này cần bootstrap riêng, platform-root không quản lý thư mục projects.
- `platform/applications/dev/platform-cloudflared-dev.yml` khai báo Application thủ công. Root chỉ nhận Application sau khi thay đổi đã lên main. Chưa tự sync connector.
- `platform/manifests/dev/cloudflared` có ServiceAccount và Deployment một replica. Không gắn token Kubernetes API, không cấp Role hoặc ClusterRole, không tạo Service inbound. Image `2026.12.0` ghim multi-arch digest từ Docker Hub. CPU request 50m/limit 250m, memory request 64Mi/limit 256Mi cần đối chiếu sức chứa thực tế trước sync. Một replica có thể gián đoạn khi rollout hoặc node lỗi.
- Container chạy UID/GID 65532, filesystem chỉ đọc, bỏ capabilities. Secret chỉ đọc ở `/etc/cloudflared/token` bằng `--token-file`. `/ready` kiểm tra Tunnel đã nối, TCP liveness giữ tiến trình sống để reconnect khi Cloudflare gặp sự cố. HTTP proxy tới Service nội bộ không mã hóa thêm chặng pod-to-Service; cần đánh giá cấu hình TLS nội bộ trước công bố route dashboard.
- `scripts/bootstrap-cloudflared-secret.py` là bước nạp Secret một lần qua terminal SSM tương tác trên control plane, cùng cách dự án bootstrap Secret Grafana. Nhập token ẩn, xác nhận cluster dev, chỉ create khi Secret chưa có. File SOPS hiện là bản lưu mã hóa, không có CMP tự reconcile Secret này. Không đổi token tự động khi sửa bản mã hóa. Cần quy trình rotation riêng.

## Thứ tự triển khai khi được tiếp tục

1. Review thay đổi, commit và PR. Bootstrap AppProject đúng SHA được review sau merge. Không apply file từ main mới hơn ngoài phạm vi review.
2. Bật control plane và worker để Kubernetes, Argo CD và Service dashboard hoạt động. Automation host chỉ cần khi dùng playbook qua host đó. Xác minh instance hiện tại bằng AWS, không lấy ID cũ trong nhật ký.
3. Vào control plane qua SSM tương tác, `sudo -i`, đặt `KUBECONFIG=/etc/kubernetes/admin.conf`, kiểm tra node Ready và các Application. Giữ SSM dự phòng.
4. Tạo namespace `cloudflare-tunnel` trước khi chạy helper Secret. Cài đúng script từ SHA đã review lên control plane, chạy `python3 bootstrap-cloudflared-secret.py`, xác nhận cluster dev rồi dán riêng token vào prompt ẩn. Người vận hành cung cấp token, không đưa vào SSM Run Command parameters, Git hoặc chat.
5. Kiểm tra Secret bằng tên, không xuất nội dung. Kiểm tra egress UDP/TCP 7844 tới Cloudflare, DNS và registry từ worker. Chưa xác minh các kết nối này trong bước offline.
6. Đồng bộ riêng Application `platform-cloudflared-dev` sau khi Project và Secret sẵn sàng. Kiểm Pod Ready, không có restart/OOM và Tunnel Healthy. Healthy chỉ chứng minh connector, chưa chứng minh quyền truy cập dashboard.
7. Đọc lại Application Access cho `argocd-dev.todicode.tech`, hai email, Google IdP, Independent MFA 8 giờ. Kiểm tra Service Argo CD và TLS nội bộ rồi mới tạo Published application route. Ứng dụng đi qua ALB. Từ 19/12, [webhook GitHub](github-webhook-dev.md) dùng hostname riêng trên Tunnel. Ingress webhook cũ đã gỡ.
8. Kiểm thử trình duyệt chưa đăng nhập, email ngoài danh sách, từng email cho phép, đăng ký TOTP riêng và yêu cầu MFA. Không ghi QR, TOTP seed, token hoặc cookie vào bằng chứng. Kiểm RBAC Argo CD riêng. Theo dõi tài nguyên trước khi thêm Grafana và Rollouts.

## Kiểm tra offline

```sh
ruby ci/test-cloudflared.rb
kubectl kustomize platform/manifests/dev/cloudflared
git -c core.autocrlf=input diff --check
```

CI render connector và thêm vào bộ manifest quét Checkov hiện có. Gate Ruby kiểm giới hạn namespace, resource, quyền, token backup là ciphertext SOPS và giữ sync thủ công. Năm ca Python kiểm guard của script bootstrap bằng dữ liệu giả. CI còn kéo image theo digest và chạy help với network none, UID 65532 và filesystem chỉ đọc để xác minh hỗ trợ token-file. Các kiểm tra này chưa kiểm chứng kết nối Tunnel, egress hoặc route.

## Troubleshooting và hoàn nguyên

- Pod `CreateContainerConfigError` hoặc lỗi mount Secret cần kiểm tra Secret đúng namespace, tên và key `token`. Không bật optional để bỏ qua lỗi.
- Pod chưa Ready và Tunnel Down cần kiểm tra egress 7844, DNS, token và log lỗi. Không dùng loglevel debug hoặc gửi log chưa rà thông tin nhạy cảm.
- Render khác dự kiến cần xem namespace và AppProject trước sync. Không mở wildcard resource hoặc tất cả namespace để tránh lỗi quyền.
- `python3 -m venv` trên Mac đang dùng trong phiên này gặp lỗi ensurepip, uv báo interpreter không hợp lệ. Kiểm tra YAML đã chuyển sang Ruby có sẵn, không yêu cầu cài thêm Python để deploy.
- Để dừng công bố, bỏ Published application route và DNS của dashboard đã thêm, giữ Access Application và SSM. Sau đó scale Deployment về 0 bằng thay đổi Git và sync thủ công. Không xóa Secret, bản mã hóa hoặc namespace chỉ để rollback Deployment. Với phiên bản lỗi, revert image/config về SHA tốt đã kiểm chứng. Chưa có SHA runtime tốt trong bước này.

Tham khảo [Kubernetes](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/deployment-guides/kubernetes/) và [Tunnel run parameters](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/run-parameters/) của Cloudflare.
