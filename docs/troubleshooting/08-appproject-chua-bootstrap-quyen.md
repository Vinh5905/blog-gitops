# 08. Application bị chặn vì AppProject chưa được bootstrap/cập nhật

- **Nhóm:** Kubernetes và Argo CD.
- **Trạng thái:** Đã khắc phục ở namespaces, monitoring, Loki và Alloy.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Gặp project không tồn tại, Namespace monitoring không được phép, hoặc `application repo ... is not permitted in project 'monitoring-dev'` dù Git đã có sourceRepos mới.

## Nguyên nhân và mức độ chắc chắn

Root Application chỉ theo dõi `platform/applications/dev`, không theo dõi `projects`. Merge manifest AppProject không tự áp nó vào cluster trong mô hình hiện tại.

## Cách debug và khắc phục đã thực hiện

1. Đọc live AppProject và status.conditions của Application lỗi.
2. Đối chiếu live sourceRepos/destinations/whitelist với file tại commit đã review.
3. Apply đúng file Project từ merge SHA trước khi sync child.
4. Refresh rồi tạo operation mới khi quyền đã cập nhật; kiểm tra resource được tạo.

## Kết quả đã xác minh và giới hạn

Namespaces về Synced/Healthy; Loki và Alloy được phép đọc chart repo rồi triển khai. Lỗi connection refused tới repo-server xảy ra đồng thời được xử lý riêng, không coi mọi lỗi đều do Project.

## Bài học và cách phòng ngừa

AppProject là quyền triển khai của Argo CD, không phải RBAC runtime của Pod. Auto-sync root không bao phủ các thư mục ngoài source.path.

## Gợi ý trả lời phỏng vấn

> Em gặp lỗi repo không được Project cho phép dù đã merge code. Em so sánh manifest với AppProject live và nhận ra Projects được bootstrap riêng. Em apply đúng revision đã review rồi retry child, đồng thời ghi rõ ownership để lần sau không bỏ sót bước.

## Lệnh hoặc cấu hình tham khảo

```bash
k -n argocd get appproject monitoring-dev -o yaml
k -n argocd get application platform-alloy-dev \
  -o jsonpath='{range .status.conditions[*]}{.type}{": "}{.message}{"\n"}{end}'
```

Chỉ apply Project từ commit đã review; không mở wildcard quyền để chữa lỗi repo.

## Bằng chứng / nơi đối chiếu

[Auto-sync nền tảng](../platform-auto-sync.md); GitOps PR #18 Loki và PR #20 Alloy.

[Quay lại danh mục](README.md)
