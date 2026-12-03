# 09. Sync monitoring thất bại vì CRD annotation vượt 262144 bytes

- **Nhóm:** Monitoring.
- **Trạng thái:** Đã khắc phục; bản sửa script đã commit.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Monitoring sync Failed với CRD `metadata.annotations` quá lớn; Grafana/exporters có thể Running nhưng Prometheus/Alertmanager chưa tạo đủ.

## Nguyên nhân và mức độ chắc chắn

Operation manual gửi `sync: {}` không mang syncOptions SSA mong muốn. Trong lần chẩn đoán Argo CD v3.6.1, operation thực tế thiếu ServerSideApply, làm client-side apply gặp giới hạn annotation của CRD lớn.

## Cách debug và khắc phục đã thực hiện

1. Đọc lỗi từng resource và so sánh spec.syncPolicy.syncOptions với operationState.operation.sync.
2. Gửi operation mới có `ServerSideApply=true` và `RespectIgnoreDifferences=true` cùng marker riêng.
3. Kiểm tra CRD Established trước khi xử lý Operator.
4. Lưu hai options vào payload của `scripts/deploy-monitoring-dev.sh`; không xóa CRD/PVC để thử lại.

## Kết quả đã xác minh và giới hạn

CRD Established; phần Operator còn cần restart sau lần cài dở (file 10). Stack cuối cùng có ba PVC Bound và sync Succeeded. Bản sửa script nằm trong commit `116e3e0`, đã lên main cùng PR #18.

## Bài học và cách phòng ngừa

Không suy ra manual operation có đúng options chỉ vì Application spec đã khai báo. Kiểm dữ liệu operation mà controller thực sự nhận.

## Gợi ý trả lời phỏng vấn

> Em bị lỗi annotation quá lớn khi cài monitoring CRD. Em đối chiếu Application spec với operation thật, thấy script gửi sync rỗng. Em truyền rõ ServerSideApply vào operation và lưu sửa script, rồi xác minh CRD và workload phục hồi.

## Lệnh chẩn đoán, khắc phục và xác minh

### Xác định operation thiếu SSA

SSM control plane:

~~~bash
k -n argocd get application platform-monitoring-dev \
  -o jsonpath='{.spec.syncPolicy.syncOptions}{"\n"}{.status.operationState.operation.sync.syncOptions}{"\n"}{.status.operationState.message}{"\n"}'
k get crd prometheuses.monitoring.coreos.com alertmanagers.monitoring.coreos.com
~~~

### Sửa và sync lại

Bản sửa lâu dài nằm ở scripts/deploy-monitoring-dev.sh: operation.sync phải chứa syncOptions, không chỉ sync rỗng. Với chart version đã review 94.2.2 và Secret bootstrap đã có, dùng hàm theo README:

~~~bash
sync_reviewed_app platform-monitoring-dev 94.2.2
~~~

Hàm truyền cả ServerSideApply=true và RespectIgnoreDifferences=true, chờ marker đúng operation rồi báo Failed/Error sớm.

### Xác minh

~~~bash
k wait crd/prometheuses.monitoring.coreos.com --for=condition=Established --timeout=120s
k wait crd/alertmanagers.monitoring.coreos.com --for=condition=Established --timeout=120s
k -n monitoring get prometheus,alertmanager
k -n argocd get application platform-monitoring-dev
~~~

**Đạt:** CRD Established, không còn lỗi annotation và workload xuất hiện. Nếu CR đã có nhưng Operator chưa tạo StatefulSet, xem hồ sơ 10. Không xóa CRD/PVC để retry.

## Vấn đáp sâu: vì sao bật SSA ở spec vẫn chưa đủ?

**Giới hạn 262144 bytes áp dụng cho gì?** Tổng kích thước annotations của resource, không phải tổng kích thước CRD. Client-side apply thường lưu last-applied-configuration; CRD schema lớn có thể làm annotation vượt giới hạn.

**Server-side apply khác gì?** API server quản lý ownership các field qua managedFields, tránh việc dựa vào bản cấu hình lớn trong last-applied annotation cho luồng apply này. Nó không phải cách bỏ mọi giới hạn Kubernetes hoặc bảo đảm mọi field conflict tự được giải quyết.

**Điểm khó của sự cố này?** Application spec đã có ServerSideApply, nhưng script tạo manual operation với sync rỗng. Bằng chứng quyết định là options trong operation thực tế, không phải chỉ đọc file YAML mong muốn. Nhận định này gắn với cách operation được tạo và Argo CD v3.6.1 đã đối chiếu.

**RespectIgnoreDifferences có sửa annotation quá lớn không?** Không. SSA xử lý cách apply; RespectIgnoreDifferences tôn trọng các trường đã cấu hình ignore khi sync. Hai tùy chọn có nhiệm vụ riêng.

**Vì sao còn phải kiểm Operator?** Cài dở CRD từng khiến Operator start lúc API thiếu. CRD Established mới là một lớp; CR, controller reconcile, StatefulSet/PVC và operation Succeeded đều phải kiểm.

**Ba mốc cần nhớ:** lỗi annotation → so spec với operation → truyền đúng options và nghiệm thu cả chuỗi reconcile.

## Bằng chứng / nơi đối chiếu

[Nhật ký monitoring: sự cố sync CRD](../monitoring-dev.md); [script triển khai](../../scripts/deploy-monitoring-dev.sh).

[Quay lại danh mục](README.md)
