# 37. Metrics cluster có dữ liệu nhưng thiếu metrics của ứng dụng

- **Nhóm:** Monitoring.
- **Trạng thái:** Đã sửa source/release/PodMonitor, bốn target UP.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Grafana có CPU/RAM Pod nhưng thiếu HTTP/JVM metrics của ứng dụng. Gateway chưa có Prometheus registry; backend security chưa cho phép endpoint Prometheus không JWT.

## Nguyên nhân và mức độ chắc chắn

Exporter hạ tầng không tự tạo metrics bên trong ứng dụng. Cần registry, Actuator exposure, security và discovery đúng management port.

## Cách debug và khắc phục đã thực hiện

1. Đối chiếu POM, properties và SecurityConfig.
2. Thêm gateway registry, expose chính xác /actuator/prometheus ở 9090 và cho phép endpoint đó trong backend.
3. Chuẩn hóa application tag/histogram, publish rồi test metrics trên green trước promote.
4. Thêm PodMonitor theo app, release=monitoring và named port management; bootstrap quyền Project.

## Kết quả đã xác minh và giới hạn

Bốn preview Java trả metrics đúng. Sau PR #13, Prometheus có bốn target up=1 và JVM metrics có application label.

## Bài học và cách phòng ngừa

Tách endpoint, discovery và dashboard query. Không cần mở management port qua public Ingress.

## Gợi ý trả lời phỏng vấn

> Em có metrics cluster nhưng thiếu metrics ứng dụng. Em kiểm registry, exposure, security rồi PodMonitor, thay vì chỉ sửa dashboard. Sau đó em xác minh bốn target UP và đúng JVM labels trên Prometheus.

## Bằng chứng / nơi đối chiếu

[Nhật ký PodMonitor](../monitoring-dev.md); [GitOps PR #13](https://github.com/Vinh5905/blog-gitops/pull/13).

[Quay lại danh mục](README.md)
