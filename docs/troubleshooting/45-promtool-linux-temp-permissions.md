# Promtool PASS trên Windows nhưng CI Linux không đọc được file tạm

Cập nhật12/12/2026. PR GitOps32 head031064c; CI48873691043/job150296643158 thất bại tại Test BlogApp alert rules. Đã xác minh nguyên nhân và kiểm bản sửa trong thư mục tạm; code repo thật chưa sửa/push ở mốc này.

## Triệu chứng và phạm vi

```text
promtool: error: stat rules.yaml: permission denied
```

Helm lint/render, Kustomize, setup Python, Install Checkov và Prepare Rollout Pod templates đều success. Promtool chưa đọc được rule, nên đây chưa phải bằng chứng PromQL/test expectation sai. Validate dashboard và scan Checkov bị skip; các bước always tổng hợp/upload báo cáo Checkov không có input rồi thất bại là hệ quả. Chưa có kết quả scan của run này.

## Nguyên nhân

Python TemporaryDirectory tạo thư mục Linux0700, chỉ owner được truy cập. Docker image Prometheus chạy mặc định user nobody (UID/GID65534 đã kiểm bằng image inspect/id), khác user tạo thư mục trên runner. Bind mount readonly giữ nguyên ràng buộc quyền POSIX, không tự cho container quyền traverse/read. File bên trong đọc được cũng vô ích nếu thư mục cha không có quyền execute/traverse cho UID đó.

Local Windows bind mount có cách ánh xạ quyền khác nên29 scenarios đã PASS nhưng không phát hiện lỗi Linux. Lần review trước bỏ sót parity về UID/file permissions; không quy nguyên nhân cho GitHub outage hoặc rule ứng dụng. Trong lab Linux đã chủ động đặt owner1001 và container đọc bằng nobody; đây là UID mô phỏng, không phải output đo UID runner của run lỗi.

## Bản sửa được kiểm chứng

Sau khi ghi xong rules.yaml/tests.yaml, trước command Docker:

```python
# The image runs as nobody; Linux temp directories default to 0700.
path.chmod(0o755)
(path / "rules.yaml").chmod(0o644)
(path / "tests.yaml").chmod(0o644)
```

Chỉ áp dụng cho thư mục tạm và hai file test không chứa Secret: groups của PrometheusRule và dữ liệu synthetic. Giữ container nobody, mount readonly, networknone, check=True và đủ29 tests; không chmod777 hoặc chạy promtool CI bằng root. Directory755 cho phép traverse/read, file644 cho phép read; owner vẫn xóa được temp files sau test.

## Kiểm chứng và giới hạn

Lab Docker Linux, image pinned digest e04987641b57704f408e31f6373ba4138ecf27cb4a165d24aabb6c38fddd0f06: tạo directory0700/file0600 với owner1001, su sang nobody và tái hiện permissiondenied. Đổi directory0755/files0644, chạy check rules/test rules vẫn bằng nobody: đủ3 rules/29 scenarios SUCCESS. Root chỉ dùng dựng owner/permissions trong container lab tạm, không phải bản sửa runner CI.

Bản runner đã chèn chmod trong review tree tạm còn được chạy với output Kustomize thật trên Docker Desktop: PASS29. Không sửa CI/code repo hoặc cluster. Còn chờ người vận hành copy/push bản sửa, PR CI trên head mới và Checkov/dashboard thực sự chạy đạt; không rerun head cũ để mong nhận code mới.

## Cách trả lời phỏng vấn

Em gặp test pass local nhưng fail Linux CI trước khi đọc được rule. Em tách lỗi môi trường khỏi logic, kiểm UID container và quyền thư mục host. Nguyên nhân là temp directory0700 của host user không cho UID65534 trong container truy cập qua bind mount. Em tái hiện bằng owner/UID khác nhau trong container Linux, rồi cấp tối thiểu traverse/read cho dữ liệu test không nhạy cảm, giữ process non-root và mount readonly. Sau đó phải xác nhận lại CI trên commit mới; local pass không được dùng thay cho bằng chứng CI Linux.


## Bản sửa actual đã kiểm trước push

Người vận hành yêu cầu kiểm tra và push. Review phát hiện ba lệnh chmod đã được dán trong list command; đã chuyển thành statements trước command=[...], sau khi ghi đủ hai file. Actual file đã qua ast.parse, promtool check rules và29 scenarios với output Kustomize thật, git diff --check PASS. Không thay UID image, --networknone, mountreadonly hoặc check=True. Chờ CI Linux trên head chứa bản sửa trước khi ghi recovery hoàn tất.


## Kết quả CI và merge đã xác nhận

Bản sửa commit96dfde3 đã được push theo yêu cầu. CI48874997724 trên đúng head96dfde3335beaf3c981379f7b0b1f82f67e5e830 success:promtool đủ3rules/29scenarios, dashboard validator và Checkov24passed/0failed/0parsingerrors. PR32 đã merge8e3ea6d52a48d9357e72c20e4b3d3aaf7e8d66c5. Đây là recovery đã xác minh trên runner Linux, thay cho trạng thái chờCI của các mốc trước. Không chạy promtool bằng root hoặc nới quyền Secret để đạt kết quả này.
