# 26. unittest discover không import được thư mục /d/... trên Git Bash

- **Nhóm:** Môi trường phát triển.
- **Trạng thái:** Đã sửa verify.sh và kiểm 44 policy tests.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

verify.sh báo `ImportError: Start directory is not importable: '/d/blog_app_microservices/scripts'` khi gọi Python trên Windows.

## Nguyên nhân và mức độ chắc chắn

Đường dẫn tuyệt đối kiểu MSYS và cách chọn Python không nhất quán với môi trường Windows. Đây là lỗi khởi tạo discovery, chưa phải lỗi logic của unit test.

## Cách debug và khắc phục đã thực hiện

1. Đọc traceback, kiểm executable Python và working directory.
2. Sửa verify.sh chạy từ repository root, discovery qua đường dẫn tương đối `scripts`.
3. Cho phép chọn executable bằng `PYTHON=python` thay vì giả định python3 giống nhau trên mọi máy.
4. Chạy lại policy tests, kiểm shell syntax và CI Linux.

## Kết quả đã xác minh và giới hạn

Policy phase trên Git Bash đạt 44 tests; source PR #14 và main CI tiếp theo thành công.

## Bài học và cách phòng ngừa

Đường dẫn shell và đường dẫn của chương trình Windows có thể khác nhau. Không tắt discovery hoặc bỏ test để né lỗi môi trường.

## Gợi ý trả lời phỏng vấn

> Script test của em chạy trên Linux nhưng lỗi discovery trên Git Bash. Em đối chiếu executable Python và đường dẫn MSYS, sửa script chạy từ root với đường dẫn tương đối. Em xác minh bằng 44 policy tests và CI.

## Lệnh hoặc cấu hình tham khảo

```bash
PYTHON=python bash scripts/verify.sh
```

Chạy tại root repo source, có đúng JDK và Docker cho các phase integration; policy tests pass không tự thay các phase sau.

## Bằng chứng / nơi đối chiếu

Source CHANGELOG ngày 01/12; source PR #14.

[Quay lại danh mục](README.md)
