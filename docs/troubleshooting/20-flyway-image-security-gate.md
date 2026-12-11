# 20. Flyway image bị security gate chặn

- **Nhóm:** CI và bảo mật.
- **Trạng thái:** Đã vá image và nghiệm thu migration; scope từng scan phải phân biệt.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Image migration có finding cấu hình chạy root và vulnerability trong runtime/base; pipeline publish bị chặn trước release.

## Nguyên nhân và mức độ chắc chắn

Ứng dụng chỉ cần các file SQL không có nghĩa image migration an toàn. Runtime, OS packages, Flyway và JDBC driver đều thuộc phần cần kiểm.

## Cách debug và khắc phục đã thực hiện

1. Đọc finding theo package/layer và tách misconfiguration khỏi CVE.
2. Chạy UID/GID 10001; lắp Flyway OSS 11.14.1, MySQL support và Connector/J 8.4.0 có checksum trên Temurin 17 đã vá.
3. Giữ clean bị vô hiệu hóa, test read-only root filesystem và kết nối MySQL qua TLS.
4. Thử migrate DB trống, validate, migrate lại và xác nhận clean bị từ chối trước publish.

## Kết quả đã xác minh và giới hạn

Ba image chạy được migration; schema history có2/1/1 migration thành công, repeat/validate và clean rejection đạt. Scan Dockerfile có0 HIGH/CRITICAL; các release sau mới có evidence image publication. Không lấy0 finding cấu hình để thay0 CVE trong image.

## Bài học và cách phòng ngừa

Security gate phải dẫn tới sửa image, không chỉ đổi threshold. Migration cần account/quyền riêng và kiểm tính lặp lại an toàn.

## Gợi ý trả lời phỏng vấn

> Image Flyway của em bị gate chặn cả quyền root và gói runtime. Em vá base, pin thành phần có checksum, chạy non-root và kiểm migration qua TLS với filesystem read-only. Em còn kiểm migrate lại và clean bị chặn trước khi publish.

## Bằng chứng / nơi đối chiếu

**Sự cố mới ngày 11/12 được tách ở [hồ sơ40](40-trivy-glibc-runtime-migration.md):** glibc cũ trong shared migration base, app PR gate xanh nhưng main migration gate đỏ. Không gộp việc vá user/runtime/JDBC lịch sử ở hồ sơ này với bản vá glibc mới hoặc nói PR migration gate đã được triển khai.

Source CHANGELOG17/11; migration-release artifacts của các release đã publish.

[Quay lại danh mục](README.md)
