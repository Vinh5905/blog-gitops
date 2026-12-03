# 34. Alloy chart render YAML lỗi do clusterRules rỗng

- **Nhóm:** Helm và observability.
- **Trạng thái:** Đã sửa và nghiệm thu log end-to-end.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Alloy chart 1.16.0 báo YAML parse error ở templates/rbac.yaml: `did not find expected '-' indicator`; native pipeline validate đã đạt.

## Nguyên nhân và mức độ chắc chắn

Template ClusterRole nối toYaml của rules và clusterRules. Khi rules có nội dung nhưng clusterRules rỗng, một [] độc lập bị chèn vào phần rules và làm YAML sai.

## Cách debug và khắc phục đã thực hiện

1. Đọc template đúng tag, không sửa pipeline đang hợp lệ.
2. Để quyền Pods get/list/watch trong rules và pods/log get trong clusterRules; tổng quyền giữ nguyên.
3. Render lại và kiểm ClusterRole chỉ có hai rule dự kiến.
4. Sau PR #20 và bootstrap Project, sync DaemonSet rồi truy vấn log trong Grafana.

## Kết quả đã xác minh và giới hạn

Render/native validate đạt; DaemonSet 3/3 Ready, mỗi Pod 2/2. Application Synced/Healthy. Loki có log postservice kèm namespace, service_name, pod, node và revision.

## Bài học và cách phòng ngừa

Helm render và native config validate kiểm hai lớp khác nhau. Chart đã pin vẫn có thể có edge case với values.

## Gợi ý trả lời phỏng vấn

> Alloy pipeline hợp lệ nhưng Helm render RBAC fail. Em đọc template thấy danh sách rỗng bị nối vào list. Em đổi cách chia hai nhóm quyền, không tăng quyền, rồi kiểm cả render và log thật tới Grafana.

## Bằng chứng / nơi đối chiếu

[GitOps PR #20](https://github.com/Vinh5905/blog-gitops/pull/20); [template RBAC](https://github.com/grafana/alloy/blob/helm-chart/1.16.0/operations/helm/charts/alloy/templates/rbac.yaml).

[Quay lại danh mục](README.md)
