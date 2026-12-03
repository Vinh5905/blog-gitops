# 10. Prometheus Operator Running nhưng không tạo Prometheus/Alertmanager

- **Nhóm:** Monitoring.
- **Trạng thái:** Đã khắc phục.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Operator 1/1 Ready; Prometheus/Alertmanager CR đã có, paused=false, nhưng chưa có StatefulSet/Pod/PVC tương ứng.

## Nguyên nhân và mức độ chắc chắn

Lần sync CRD trước thất bại khiến Operator khởi động khi các API resource cần thiết chưa được cài. Log startup ghi API chưa installed, chỉ thấy một phần controller được khởi động.

## Cách debug và khắc phục đã thực hiện

1. Xác minh cả 10 monitoring CRD Established và các CR đã tồn tại.
2. Đọc log startup của Operator thay vì kết luận từ dòng TLS lỗi không liên quan.
3. Restart riêng Deployment Operator sau khi CRD đầy đủ.
4. Chờ StatefulSet, Pod và PVC được reconcile; chạy sync hoàn chỉnh mới để nghiệm thu.

## Kết quả đã xác minh và giới hạn

Prometheus và Alertmanager xuất hiện, mỗi Pod 2/2 Running; cùng Grafana có ba PVC Bound. Full sync mới về Succeeded.

## Bài học và cách phòng ngừa

Pod Ready chỉ nói tiến trình đang qua probe, không chứng minh mọi controller nội bộ được khởi tạo hoặc mọi CR đã reconcile.

## Gợi ý trả lời phỏng vấn

> Sau khi sửa CRD, Operator vẫn Running nhưng không sinh workload. Em kiểm từ CRD tới CR rồi đọc log startup, thấy nó khởi động lúc API còn thiếu. Restart đúng Operator sau khi CRD đầy đủ đã làm các StatefulSet được tạo, không cần xóa dữ liệu.

## Bằng chứng / nơi đối chiếu

[Nhật ký Operator và workload](../monitoring-dev.md).

[Quay lại danh mục](README.md)
