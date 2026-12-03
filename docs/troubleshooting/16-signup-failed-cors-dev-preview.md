# 16. Signup failed do cấu hình CORS không có origin dev và preview

- **Nhóm:** Ứng dụng và release.
- **Trạng thái:** Đã sửa, kiểm preview rồi promote.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Frontend mở được nhưng signup báo `Signup failed` khi dùng domain dev hoặc `http://127.0.0.1:18080`.

## Nguyên nhân và mức độ chắc chắn

Allowlist origin của ba backend chưa bao phủ các origin triển khai thực tế. CORS thuộc request của trình duyệt; một curl không có Origin thành công không loại trừ lỗi này.

## Cách debug và khắc phục đã thực hiện

1. Tái hiện luồng từ frontend, đối chiếu HTTP Origin và hành vi backend.
2. Đưa allowlist vào `APP_CORS_ALLOWED_ORIGINS` ở user/post/comment; GitOps cung cấp domain dev và origin preview.
3. Chạy integration/smoke có Origin; thử cả origin hợp lệ và origin ngoài danh sách.
4. Publish image, sync config/release, kiểm Service preview trước khi promote backend.

## Kết quả đã xác minh và giới hạn

Ba preview service đều cho phép hai origin cần thiết và từ chối origin lạ bằng 403. Active hashes sau promote khớp preview đã kiểm. Lần nghiệm thu release 02/12 có 13 HTTPS/API checks gồm signup/login/posts/comments, 401 với JWT lỗi và 403 khi vi phạm ownership.

## Bài học và cách phòng ngừa

Không dùng wildcard hoặc tắt security chỉ để làm frontend hết lỗi. Kiểm cả đường thành công và đường từ chối; không coi mọi Signup failed đều là CORS.

## Gợi ý trả lời phỏng vấn

> Web mở được nhưng đăng ký thất bại. Em đối chiếu origin thực tế với allowlist backend, chuyển danh sách origin thành cấu hình theo môi trường, rồi kiểm cả origin được phép và bị chặn trên green trước promote. Sau release, luồng signup/login và CRUD được smoke test lại.

## Lệnh chẩn đoán, khắc phục và xác minh

### Tái hiện CORS bằng request có Origin

Git Bash local; chọn path API thực tế từ browser Network. Preflight không cần gửi username/password:

~~~bash
read -r -p "Exact affected HTTPS API URL: " api_url

curl -sS -D - -o /dev/null -X OPTIONS "$api_url" \
  -H 'Origin: https://dev.blogapp.todicode.tech' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'

curl -sS -D - -o /dev/null -X OPTIONS "$api_url" \
  -H 'Origin: http://127.0.0.1:18080' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'

curl -sS -D - -o /dev/null -X OPTIONS "$api_url" \
  -H 'Origin: https://unlisted.example.invalid' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
~~~

### Bản sửa cấu hình

Trong ConfigMap values của từng backend, giữ các trường đang có và đặt:

~~~yaml
APP_CORS_ALLOWED_ORIGINS: "https://dev.blogapp.todicode.tech,http://127.0.0.1:18080"
~~~

Source ba backend đọc biến này; không mặc định mọi service đã support env chỉ bằng cách thêm ConfigMap. Repo source dùng JDK 17/Docker cho tests:

~~~bash
cd /d/blog_app_microservices
PYTHON=python bash scripts/verify.sh
~~~

Publish image đã kiểm, sync config trước app và kiểm green trước promote. Không dùng wildcard để thay allowlist.

**Đạt:** hai origin hợp lệ có Access-Control-Allow-Origin khớp, origin lạ bị từ chối; rồi browser signup/login thật thành công. OPTIONS pass không thay test POST nghiệp vụ.

## Vấn đáp sâu: CORS, xác thực và blue/green

**CORS khác authentication thế nào?** CORS kiểm chính sách origin cho truy cập từ trình duyệt. JWT kiểm identity/quyền người gọi. Một request có JWT hợp lệ vẫn có thể bị chặn do origin; cho phép origin không làm endpoint nghiệp vụ mất yêu cầu xác thực.

**Vì sao curl thường thành công mà browser lỗi?** Curl không tự thực thi chính sách browser CORS. Để tái hiện phải gửi Origin, kiểm preflight khi có và đọc response headers; cuối cùng vẫn kiểm request thật từ browser.

**Cùng domain bên ngoài thì có cần CORS không?** Request browser cùng origin thường không cần nới CORS cho cross-origin. Tuy nhiên backend/proxy có thể vẫn xử lý Origin và forwarded headers; cần đối chiếu luồng request thực tế, không mặc định cứ có microservices là cross-origin.

**Vì sao test origin bị cấm?** Chỉ test happy path có thể vô tình chấp nhận wildcard hoặc allowlist quá rộng. Bản sửa cần cho phép đúng hai origin dự kiến và từ chối origin ngoài danh sách.

**Vì sao test green trước promote?** Kiểm bản backend mới qua preview mà chưa đổi traffic active. Tuy nhiên preview frontend không tự kéo mọi dependency sang preview; phải biết endpoint nào đang test và xác nhận hash.

**Ba mốc cần nhớ:** tái hiện bằng Origin → allowlist theo môi trường → kiểm positive/negative trên green, rồi kiểm browser sau promote.

## Bằng chứng / nơi đối chiếu

Source CHANGELOG ngày 29/11 và 02/12; output PASS CORS preview trong phiên làm việc.

[Quay lại danh mục](README.md)
