# 27. Local verify lỗi JaCoCo/Lombok vì dùng JDK 26 thay JDK 17

- **Nhóm:** Môi trường phát triển.
- **Trạng thái:** CI JDK 17 đã đạt; chưa xác nhận đã đổi JDK mặc định local.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Local verify báo JaCoCo `unsupported class file major version 70`, rồi compile thiếu Lombok-generated methods. Report cũ trong target vẫn tồn tại.

## Nguyên nhân và mức độ chắc chắn

Máy local dùng Java 26, khác baseline Java 17 của dự án. Đây là bằng chứng toolchain mismatch; chưa thể quy lỗi cho thay đổi metrics.

## Cách debug và khắc phục đã thực hiện

1. Đối chiếu java -version, toolchain và module đầu tiên lỗi.
2. Không tính report cũ trong target là kết quả của lần chạy mới.
3. Kiểm exact head trên CI dùng JDK 17.
4. Chuẩn hóa JAVA_HOME/PATH hoặc toolchain để tránh lặp lại; việc sửa JDK mặc định local cần nghiệm thu riêng.

## Kết quả đã xác minh và giới hạn

Bốn Java verify trên CI JDK 17 đạt. Không có bằng chứng đã đổi JDK mặc định local.

## Bài học và cách phòng ngừa

Compiler, bytecode, instrumentation và annotation processor phải tương thích.

## Gợi ý trả lời phỏng vấn

> Local build lỗi JaCoCo và Lombok sau khi thêm metrics. Em kiểm Java thì thấy máy dùng 26 trong khi dự án dùng 17. Em xác minh trên đúng JDK, không kết luận lỗi do tính năng mới và không dùng report test cũ.

## Bằng chứng / nơi đối chiếu

[Nhật ký Review source metrics](../monitoring-dev.md).

[Quay lại danh mục](README.md)
