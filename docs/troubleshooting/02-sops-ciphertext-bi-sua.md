# 02. SOPS từ chối ciphertext bị sửa

- **Nhóm:** Secrets và CMP.
- **Trạng thái:** Kiểm thử âm đã đạt; không phải outage.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Bản sao ciphertext bị sửa báo `cipher: message authentication failed`, `rc=25`, `stdout=[]`.

## Nguyên nhân và mức độ chắc chắn

AES-GCM phát hiện dữ liệu mã hóa hoặc thông tin xác thực không còn khớp. Trong bài này, nguyên nhân đã biết vì chủ động sửa trường ciphertext trên fixture.

## Cách debug và khắc phục đã thực hiện

1. Render file gốc trước để chứng minh key và renderer hoạt động.
2. Tạo bản sao trong container tạm, sửa riêng dữ liệu mã hóa của giá trị smoke test.
3. Xác nhận SOPS trả mã lỗi và renderer không xuất YAML.
4. Bỏ fixture, dùng lại ciphertext gốc; không chỉnh ciphertext thủ công để thay giá trị secret.

## Kết quả đã xác minh và giới hạn

File gốc chạy được, file bị sửa bị chặn. Đây là bằng chứng tính toàn vẹn và hành vi fail khi decrypt lỗi, không phải bằng chứng đã xử lý một vụ tấn công thật.

## Bài học và cách phòng ngừa

Muốn đổi secret phải sửa plaintext bằng quy trình SOPS rồi mã hóa lại. Không bỏ bước kiểm tra authentication của ciphertext.

## Gợi ý trả lời phỏng vấn

> Em tạo một negative test bằng cách sửa ciphertext trong bản sao tạm. SOPS phát hiện authentication tag không hợp lệ và renderer dừng, stdout không có manifest. Test này giúp em kiểm chứng pipeline không che lỗi giải mã.

## Bằng chứng / nơi đối chiếu

[Test ciphertext](../cmp-test-cases.md).

[Quay lại danh mục](README.md)
