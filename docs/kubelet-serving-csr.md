# Tự động duyệt kubelet serving CSR trên dev

Cập nhật 02/12/2026. [PR #8](https://github.com/Vinh5905/blog-gitops/pull/8) đã merge thành SHA `c7a6f080cbc69cab97c74016de20ef000b3a447a`, xác nhận qua GitHub API. Controller đã triển khai qua Argo CD và đã xác nhận end-to-end auto approval serving CSR khi thêm một worker thật ở AZ 1b.

## Hiện trạng

- Hai ASG theo AZ đã hoạt động; kubelet client bootstrap được duyệt tự động.
- `serverTLSBootstrap: true` cho phép kubelet yêu cầu và gia hạn chứng chỉ serving, không tự cấp quyền approval.
- Serving CSR hiện được quản trị viên đối chiếu rồi approve. Nếu thiếu chứng chỉ, logs/exec và thu thập metrics qua HTTPS kubelet có thể lỗi TLS dù Node Ready.

## Phương án GitOps

- Controller PostFinance `kubelet-csr-approver`, Helm chart 1.2.16 từ https://postfinance.github.io/kubelet-csr-approver.
- Dự kiến hai file source để người vận hành tự thêm: `projects/certificates-dev.yml` và `platform/applications/dev/platform-certificates-dev.yml`.
- AppProject chỉ cho repo chart này, namespace kube-system, ClusterRole/ClusterRoleBinding và ServiceAccount/Service/Deployment.
- Một replica trên control plane, toleration control-plane NoSchedule, leader election tắt. Không cần IAM role hoặc AWS token.
- Regex DNS `^ip-10-10-(10|11)-[0-9]{1,3}\.ap-southeast-1\.compute\.internal$`; IP thuộc `10.10.10.0/24` hoặc `10.10.11.0/24`.
- Không bypass DNS resolution hoặc hostname. Chỉ cho một DNS SAN. Bỏ qua requester không phải system:node và không tự deny CSR không đạt điều kiện.
- Controller kiểm tra signer, requester/CommonName và DNS/IP theo cơ chế của dự án. Đây không phải xác minh tồn tại EC2 hoặc thành viên ASG qua AWS API; mô hình tin cậy phụ thuộc thông tin xác thực kubelet và DNS nội bộ.
- Controller chỉ approve; kube-controller-manager tiếp tục ký và kubelet lấy chứng chỉ.

## Đã kiểm tra

- Đã đọc README, values và deployment template tại tag v1.2.16.
- Đã tải chart từ index chính thức, xác minh SHA256 `2058b0f8e78ae1b8bee4a48fb39152bb6be4986486d73592ad2649c6f72cb268`.
- Render trong thư mục tạm bằng Helm thành công. Không sửa source để kiểm tra.
- Chart sinh ServiceAccount, ClusterRole, ClusterRoleBinding, Service và Deployment. ClusterRole chỉ cho approve signer `kubernetes.io/kubelet-serving`, không cấp cluster-admin.
- Đã triển khai và kiểm thử CSR mới theo bằng chứng bên dưới. Chưa kiểm thử gia hạn chứng chỉ tới hạn thực tế. Không xóa private key/chứng chỉ kubelet đang dùng chỉ để tạo bài test.

## Bằng chứng triển khai do người vận hành cung cấp

- `certificates-dev` AppProject được tạo từ raw URL pin SHA merge; platform-root-dev đã đạt syncResult revision tương ứng và operation Succeeded.
- Application con được sync chart 1.2.16; operation Succeeded, Deployment `kubelet-csr-approver` successfully rolled out, Application Synced/Healthy.
- Log ghi nhận version tag v1.2.16, commit `789fb56500e575cbf8beef04aea7442b1775993a`, controller CertificateSigningRequest đã khởi động với một worker; không thấy lỗi trong đoạn log được gửi.
- Lệnh get pods bị vỡ lúc paste (`/name=kubelet-csr-approver: not found`); đây là lỗi shell, không phải bằng chứng controller lỗi. Chưa nhận được bảng Pod/node placement.
- Kết quả ban đầu trên xác nhận cài đặt và khởi động. Nghiệm thu CSR mới được thực hiện tiếp ở mục sau; renewal tới hạn chưa được nghiệm thu riêng.

## Nghiệm thu auto approval với worker mới

- Người vận hành tăng desired của ASG 1b từ 1 lên 2; min giữ 1/max 2. EC2 mới `i-01b803623ed3c455d`, node `ip-10-10-11-152.ap-southeast-1.compute.internal`, providerID `aws:///ap-southeast-1b/i-01b803623ed3c455d`.
- SSM Automation `cff10645-a5ca-4a10-979c-5cab257ecfd6` đã Success; worker mới InService/Healthy. Người vận hành gửi bảng ba worker Ready và control plane Ready.
- CSR client mới `csr-mfqmb` và serving mới `csr-tv6vs` đều Approved/Issued trong output người vận hành, không yêu cầu chạy approve thủ công trong quy trình thử nghiệm.
- Kiểm tra độc lập bằng read-only SSM Command `2d51d114-da61-453b-8c8d-889496756d5d`, Success/rc=0: serving CSR có reason `kubelet-serving cert validated`, message `CSR complied with kubelet-csr-approver validation process`.
- Log controller ghi chính xác `CSR approved` cho `csr-tv6vs`; đây là bằng chứng auto approval, thay vì chỉ suy luận từ trạng thái Approved của CSR.
- Metrics Server đã trả CPU/RAM cho node mới. Controller được xác nhận 1/1 Running trên control plane qua output người vận hành.
- Hiện tại lần đọc AWS cuối ghi ASG 1b min 1/desired 2/max 2. Đang hướng dẫn thu hồi đúng worker thử nghiệm qua Auto Scaling API có decrement desired và giữ termination hook/NTH drain; chưa ghi nhận đã thu hồi thành công.

Lần đọc AWS tiếp theo ngày 02/12 xác nhận ASG 1b đã min 1/desired 1/max 2, chỉ còn worker gốc i-004b4a51a3a53758e InService; worker thử nghiệm không còn trong danh sách ASG. Capacity đã trở về mức trước thử nghiệm. Chưa ghi thêm bằng chứng timeline drain hoặc trạng thái EC2 cuối cùng vì lần kiểm tra này chỉ đọc membership ASG.

## Review code đã push

- Head `4174ca81e0f6c4d76685659d62cf63b425b96f14`, chỉ thêm đúng hai file AppProject/Application, không kèm thay đổi dở trong `charts/blogapp/values.yaml` hoặc docs local.
- Đã render lại chart bằng chính values trong file đã push; image đúng `ghcr.io/postfinance/kubelet-csr-approver:v1.2.16`, các biến môi trường khớp cấu hình, cả năm resource đều được AppProject cho phép.
- Kiểm tra regex chấp nhận hostname worker 1a/1b, loại hostname subnet khác và hậu tố giả mạo. Diff whitespace check thành công.
- [GitOps CI run 46728973994](https://github.com/Vinh5905/blog-gitops/actions/runs/46728973994) đã hoàn tất thành công, check Helm render gate pass trên đúng head trên. Sau review, người vận hành đã merge PR. Workflow hiện render chart ứng dụng BlogApp; việc render chart CSR approver nêu trên là kiểm tra riêng trong phiên review, chưa phải gate riêng trong workflow.

## Thứ tự tiếp tục

1. Người vận hành thêm hai file, commit/push đúng hai đường dẫn; giữ thay đổi dở ở chart ứng dụng ngoài commit.
2. Review PR và merge, áp dụng AppProject theo đúng SHA đã merge.
3. Sync platform-root-dev để đăng ký Application mới, rồi sync platform-certificates-dev.
4. Controller Ready và auto approval CSR mới đã được nghiệm thu như trên. Tiếp tục thu hồi worker thử nghiệm, xác nhận desired trở về 1 và Node cũ đã được dọn đúng luồng termination. Renewal tới hạn vẫn chưa được kiểm thử riêng.

Hướng dẫn triển khai sau merge dùng SSM trực tiếp vào control plane `i-0d771914a601b65ce`, hàm `k` với admin.conf. Người vận hành đã áp dụng AppProject từ raw GitHub URL pin SHA merge ở trên, sync root tới SHA đó, rồi sync Application con theo chart 1.2.16; output thực tế đã được ghi nhận ở mục bằng chứng triển khai.

## Tài liệu

- https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-certs/#enabling-signed-kubelet-serving-certificates
- https://github.com/postfinance/kubelet-csr-approver/blob/v1.2.16/README.md
- https://github.com/postfinance/kubelet-csr-approver/blob/v1.2.16/charts/kubelet-csr-approver/values.yaml
