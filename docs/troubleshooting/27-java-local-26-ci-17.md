# 27. Local verify lỗi JaCoCo/Lombok vì dùng JDK 26 thay JDK 17

- **Nhóm:** Môi trường phát triển.
- **Trạng thái:** CI JDK 17 đạt; ngày 11/12 local full verify cũng đạt bằng JDK 17 portable, không đổi JDK mặc định Windows 26.
- **Mốc:** lỗi gốc đầu tháng12, bổ sung nghiệm thu local 11/12/2026. Không phải kiểm tra live khi viết docs.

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

Bốn Java verify trên CI JDK 17 đạt. Ngày 11/12 đã chọn JDK 17 riêng cho phiên local và verify đạt; không đổi JDK mặc định. Không dùng thành công này để nói build dưới Java 26 đã được sửa tương thích.

## Bổ sung 11/12: nghiệm thu local bằng toolchain đúng

Sau khi xử lý [Maven Launcher/MSYS](39-maven-launcher-msys-no-pathconv.md), `mvnw -version` cho thấy Java 26.0.2.1 của Windows. Đây là bước xác định toolchain, không phải một lần mới chạy lại toàn bộ test dưới26 rồi kết luận lỗi JaCoCo tái diễn.

Đã dùng Temurin17.0.21.1+2 portable từ release chính thức, kiểm SHA256 trước giải nén. Asset `OpenJDK 17U-jdk_x64_windows_hotspot_17.0.21.1_2.zip`, SHA256:

~~~text
eafba0944f777abdc74d5aad16049c9b5a1275b6ce99e2939ba9f7f3e6f08c87
~~~

Đặt JAVA_HOME/PATH trong scope phiên, bỏ biến MSYS ảnh hưởng Maven, chạy full `scripts/verify.sh` exit0: 44 policy tests, 32 Java tests (5/12/7/8 theo Gateway/Auth/Post/Comment), các JaCoCo gate, hai frontend tests và production build. Compose smoke sau đó PASS. Hai npm moderate findings vẫn được ghi nhận riêng, không tuyên bố zero vulnerability.

Lệnh scope JAVA_HOME và verify nằm ở [hồ sơ39](39-maven-launcher-msys-no-pathconv.md). Không dùng đường dẫn temp đã hết hạn làm JDK mặc định, không cần gỡ JDK 26 khỏi Windows chỉ để chạy đúng baseline dự án.

## Bài học và cách phòng ngừa

Compiler, bytecode, instrumentation và annotation processor phải tương thích.

## Gợi ý trả lời phỏng vấn

> Local build lỗi JaCoCo và Lombok sau khi thêm metrics. Em kiểm Java thì thấy máy dùng 26 trong khi dự án dùng 17. Em xác minh trên đúng JDK, không kết luận lỗi do tính năng mới và không dùng report test cũ.

## Bằng chứng / nơi đối chiếu

[Nhật ký Review source metrics](../monitoring-dev.md).

[Quay lại danh mục](README.md)
