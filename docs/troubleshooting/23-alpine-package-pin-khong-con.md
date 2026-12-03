# 23. Docker build lỗi vì Alpine không còn package version đã pin

- **Nhóm:** CI và bảo mật.
- **Trạng thái:** Đã sửa pin và base.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Frontend Docker build không cài được libexpat 2.8.5-r0 dù các gate source/test trước đó đạt.

## Nguyên nhân và mức độ chắc chắn

Repository Alpine đã thay package revision; pin chính xác một bản bị gỡ làm image không build được.

## Cách debug và khắc phục đã thực hiện

1. Đọc lỗi apk để phân biệt package không tồn tại với lỗi ứng dụng.
2. Đối chiếu base digest, Alpine version/architecture và package index cùng nhánh.
3. Refresh base unprivileged Nginx và đặt minimum patched libexpat 2.10.0-r0 trong thiết kế đã chọn.
4. Rebuild rồi scan image; kiểm việc cho phép revision mới không bỏ yêu cầu bản vá tối thiểu.

## Kết quả đã xác minh và giới hạn

Bản sửa được đưa vào luồng build/security tiếp theo. Changelog ngày 17/11 ghi rõ nguyên nhân package rotation; không gọi package mirror ngẫu nhiên là cách sửa.

## Bài học và cách phòng ngừa

Pin base digest và tái lập dependency cần đi cùng quy trình cập nhật bảo mật; pin package revision không tồn tại làm pipeline mất khả năng build.

## Gợi ý trả lời phỏng vấn

> Một Docker build của em hỏng vì Alpine đã gỡ revision package đang pin. Em kiểm package index đúng nhánh và kiến trúc, cập nhật base cùng phiên bản vá tối thiểu rồi rebuild/scan. Em học được cách cân bằng khả năng tái lập với package security updates.

## Bằng chứng / nơi đối chiếu

Source CHANGELOG mục Fix frontend build after Alpine package rotation,17/11.

[Quay lại danh mục](README.md)
