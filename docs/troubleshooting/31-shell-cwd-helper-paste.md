# 31. Lệnh shell hỏng vì sai thư mục, thiếu helper hoặc paste cả prompt

- **Nhóm:** Môi trường phát triển.
- **Trạng thái:** Đã sửa cách chạy; cần duy trì quy ước cho mỗi session.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Gặp FileNotFoundError ở sai repo; dev_kubectl not found trong SSM shell mới; syntax error khi paste cả prompt/traceback; hai lệnh dính thành blogapp-devdev_kubectl.

## Nguyên nhân và mức độ chắc chắn

Máy local, automation host và control plane có cwd, executable và shell functions khác nhau. Function không tự đi theo phiên SSM mới; prompt không phải code.

## Cách debug và khắc phục đã thực hiện

1. Xác định máy, shell, pwd và git branch trước khi chạy.
2. Chỉ copy code block, không copy prompt/output/traceback.
3. Khởi tạo lại helper dev_kubectl hoặc k trong đúng session.
4. Chạy từng khối và chờ prompt trở lại, tránh paste vào lệnh đang dở.

## Kết quả đã xác minh và giới hạn

Các bước Ansible/kubectl và triển khai tiếp tục được. Đây là nhóm lỗi thao tác, không tự chứng minh cluster có vấn đề.

## Bài học và cách phòng ngừa

Runbook phải nêu nơi chạy và điều kiện đầu vào. Không thay source để chữa cwd hoặc shell function.

## Bổ sung 11/12: paste hỏng, whitespace và review thiếu file

### Lệnh đang chạy khác với lệnh nhìn thấy trong chat

Đã gặp các đoạn `-> -for`, `-> -timeout`, `k -n` dở và selector bị đứt giữa dòng. Shell báo `...: not found` không phải bằng chứng Kubernetes thiếu resource; đọc lại câu lệnh đã thực sự chạy. Chỉ copy code block, không lấy `$`, `>` hay prompt `WIndows@...`; chạy từng block khi prompt đã trở lại. Ctrl+C để thoát câu lệnh đang dở, sau đó nhập lại khối hoàn chỉnh.

Đọc trạng thái hiện tại bằng một lệnh ngắn trước khi sync/restart thêm:

~~~bash
k -n argocd get application platform-alloy-dev
k -n monitoring get pods -l app.kubernetes.io/instance=monitoring-alloy
~~~

Các lệnh trên ở control plane đã định nghĩa `k`; `git`/Helm local ở Git Bash. `kubectl get pods,pvc -w` chỉ watch một resource type được hỗ trợ theo cách dùng đã gặp; tách `get pods -w` và `get pvc` khi cần, không sửa workload vì lỗi cú pháp watch.

### `git diff --check` chặn blank line EOF

Thông báo thực tế: `charts/blogapp/values.yaml:42: new blank line at EOF`. Hai file values được chuẩn hóa kết thúc bằng đúng một newline. Chạy ở **Git Bash repo GitOps**, chỉ sửa hai file chỉ định và review diff ngay sau đó:

~~~bash
cd /d/blog-gitops
python - <<'PY'
from pathlib import Path

for name in ("charts/blogapp/values.yaml", "environments/dev/values.yaml"):
    path = Path(name)
    text = path.read_text(encoding="utf-8-sig")
    path.write_text(text.rstrip("\r\n") + "\n", encoding="utf-8", newline="\n")
PY
git diff --check
git diff -- charts/blogapp/values.yaml environments/dev/values.yaml
~~~

Lệnh chỉ chuẩn hóa newline, không sửa business values. LF→CRLF là cảnh báo Git về chuyển đổi line endings, khác lỗi whitespace mà diff-check phát hiện. Không chạy formatter hàng loạt cả repo để chữa một dòng EOF.

### File mới không có trong diff stat và bản sửa mới lưu một template

`git diff --stat` mặc định chỉ phản ánh thay đổi tracked chưa stage; không liệt kê đủ file untracked như `_helpers.tpl`. Trước commit cần xem cả status, diff tracked và staged:

~~~bash
git status --short --branch
git diff --stat
git diff --cached --stat
git diff -- charts/blogapp/templates/backend-rollouts.yaml \
  charts/blogapp/templates/migration-jobs.yaml
~~~

Với bản vá truststore, lúc đầu chỉ backend template được lưu; migration template vẫn cú pháp hợp lệ nên HelmPASS. Review file thật và render đủ sáu workload mới phát hiện phần thiếu. Sau đó người vận hành đã thêm cả hai file và nghiệm thu. Chi tiết [hồ sơ41](41-rds-truststore-init-restart-alias.md).

Khi stage, liệt kê file thuộc thay đổi đã review, rồi xem `git diff --cached --check` và staged diff; không dùng file count của plain stat để kết luận helper đã vào commit. Việc đổi branch sang `feat/java-agent-tracing` là tuân convention, không phải bản vá ứng dụng.

## Gợi ý trả lời phỏng vấn

> Khi làm với nhiều shell, em từng chạy sai host và thiếu hàm kubectl. Em chuẩn hóa hướng dẫn local/automation/control plane, kiểm cwd và chỉ copy khối lệnh. Nhờ vậy em tránh nhầm lỗi shell thành lỗi hạ tầng.

## Bằng chứng / nơi đối chiếu

Output FileNotFoundError, dev_kubectl not found và prompt dính trong phiên làm việc.

[Quay lại danh mục](README.md)
