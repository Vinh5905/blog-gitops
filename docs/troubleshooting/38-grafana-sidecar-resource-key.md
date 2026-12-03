# 38. Grafana sidecar vẫn đọc cả Secret dù muốn chỉ đọc ConfigMap

- **Nhóm:** Monitoring.
- **Trạng thái:** Đã sửa key và kiểm bản render.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Values bản đầu ghi `resources: configmap` nhưng Deployment render vẫn có RESOURCE=both.

## Nguyên nhân và mức độ chắc chắn

Chart dùng key `resource` số ít. Helm không nhất thiết báo mọi unknown key, nên YAML parse pass chưa chứng minh cấu hình có hiệu lực.

## Cách debug và khắc phục đã thực hiện

1. Đối chiếu values/template và env RESOURCE, NAMESPACE thực sự render.
2. Sửa cả dashboard/datasource sidecar thành resource: configmap.
3. Đặt rbac.namespaced=true và searchNamespace=monitoring.
4. Kiểm Role/RoleBinding; không suy ra target filter đã xóa mọi quyền Secret của Role.

## Kết quả đã xác minh và giới hạn

PR #11 cuối sinh RESOURCE=configmap, NAMESPACE=monitoring và bỏ ClusterRole/Binding tương ứng của Grafana. Role template vẫn có thể đọc Secret trong namespace; giới hạn này được ghi rõ.

## Bài học và cách phòng ngừa

Filter discovery và quyền RBAC là hai lớp. Đọc manifest render giúp phát hiện key bị bỏ qua.

## Gợi ý trả lời phỏng vấn

> Em muốn sidecar chỉ đọc ConfigMap nhưng render vẫn là both. Em tìm ra sai key resources/resource, sửa rồi kiểm Deployment và RBAC. Em phân biệt rõ giới hạn discovery với quyền thực tế của Role.

## Bằng chứng / nơi đối chiếu

[Nhật ký PR #11](../monitoring-dev.md); [GitOps PR #11](https://github.com/Vinh5905/blog-gitops/pull/11).

[Quay lại danh mục](README.md)
