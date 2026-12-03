# 19. Maven/Trivy dependency resolution thất bại vì HTTP 429

- **Nhóm:** CI và bảo mật.
- **Trạng thái:** Đã cấu hình mirror và kiểm chứng các lần CI sau.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

CI nhiều lần không tải được Maven distribution, plugin hoặc dependency từ Maven Central, gặp HTTP 429. Cấu hình ở runner chưa tự áp dụng vào build stage Docker.

## Nguyên nhân và mức độ chắc chắn

Nguồn tải giới hạn request. Maven Wrapper, Maven dependency resolver, scanner và Docker build có đường cấu hình riêng; sửa một nơi không bao phủ mọi nơi.

## Cách debug và khắc phục đã thực hiện

1. Đọc URL và HTTP status để tách lỗi download khỏi compile/test.
2. Dùng Google Maven Central mirror cho wrapper, Maven settings của module, Sonar và Trivy theo quy trình đã chọn.
3. Copy settings vào Docker build context và truyền rõ cho các bước warm-up/package.
4. Cache theo POM và settings; chạy lại verify/scan thay vì bỏ gate.

## Kết quả đã xác minh và giới hạn

Mirror trả 200 cho các artifact cần thiết; bốn Docker build đi qua bước tải Maven và dependency resolution. Các full CI sau đạt. Không cam kết mirror không bao giờ rate-limit.

## Bài học và cách phòng ngừa

Lỗi dependency resolution có thể làm nhiều gate cùng fail/skip; tìm lỗi đầu tiên, không sửa từng gate dây chuyền.

## Gợi ý trả lời phỏng vấn

> CI bị HTTP 429 khi tải Maven. Em xác định đây là lỗi nguồn dependency, cấu hình mirror nhất quán ở runner lẫn Docker build và cache theo inputs. Em vẫn giữ test/security gates rồi chạy lại toàn bộ luồng để kiểm chứng.

## Bằng chứng / nơi đối chiếu

Source CHANGELOG17–18/11; [CI run36143792724](https://github.com/Vinh5905/blog_app_microservices/actions/runs/36143792724).

[Quay lại danh mục](README.md)
