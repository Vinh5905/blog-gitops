# 17. Navbar mobile không mở/đóng đúng

- **Nhóm:** Ứng dụng và release.
- **Trạng thái:** Bản sửa đã merge và release; không tự nhận là full UI regression.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Khi test frontend ở giao diện mobile, nút menu collapse không hoạt động đúng.

## Nguyên nhân và mức độ chắc chắn

Frontend thiếu phần tích hợp hành vi collapse cần thiết trong entrypoint; bản sửa tập trung ở `blog-client/src/index.jsx`. Hồ sơ hiện có không đủ để trích diff chi tiết của thư viện ở commit cũ.

## Cách debug và khắc phục đã thực hiện

1. Kiểm trực tiếp frontend thay vì chỉ dựa npm build xanh.
2. Bổ sung tích hợp collapse ở entrypoint và build lại.
3. Đưa qua nhánh fix/mobile-navbar-collapse, PR/CI rồi cập nhật digest GitOps.
4. Mở green để kiểm giao diện trước promote.

## Kết quả đã xác minh và giới hạn

Bản frontend mới có preview hash6d956bc874 và được promote làm active. Không suy ra tất cả luồng signup/backend đã tốt từ việc navbar hoạt động; sau đó vẫn phát hiện CORS riêng.

## Bài học và cách phòng ngừa

Build thành công không chứng minh tương tác UI đúng. Tách lỗi UI khỏi lỗi API bằng cách kiểm theo từng hành vi.

## Gợi ý trả lời phỏng vấn

> Trong lúc demo thử mobile, em phát hiện menu không collapse đúng dù build qua. Em sửa tích hợp frontend, kiểm green rồi promote. Bài học là CI build và kiểm tương tác thực tế bổ sung cho nhau, không thay thế nhau.

## Bằng chứng / nơi đối chiếu

Nhánh fix/mobile-navbar-collapse, file index.jsx và output preview/promotion trong lịch sử phiên làm việc.

[Quay lại danh mục](README.md)
