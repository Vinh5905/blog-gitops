# 01. SOPS không giải mã được vì container thiếu age private key

- **Nhóm:** Secrets và CMP.
- **Trạng thái:** Đã xử lý trong kiểm thử local.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Renderer báo `Failed to get the data key`, không tìm được age identities, trả `rc=128` và `stdout=[]`.

## Nguyên nhân và mức độ chắc chắn

Container được mount repo nhưng không được mount age private key. File `secrets.enc.yaml` chứa recipient và ciphertext; chúng không thay thế private key.

## Cách debug và khắc phục đã thực hiện

1. Đọc stderr để phân biệt thiếu identity với ciphertext hỏng.
2. Mount file age key từ thư mục secrets ngoài Git vào container ở chế độ read-only.
3. Đặt `SOPS_AGE_KEY_FILE` trỏ tới đường dẫn bên trong container.
4. Chạy renderer với file gốc và kiểm tra exit code; không in nội dung Secret đã giải mã.

## Kết quả đã xác minh và giới hạn

File gốc render thành công sau khi cấp đúng key. Bài thiếu key tiếp tục thất bại đúng kỳ vọng, không xuất manifest rỗng như một lần render thành công.

## Bài học và cách phòng ngừa

Secret mã hóa có thể nằm trong Git; private key phải được cấp qua một kênh riêng. Kiểm tra mount path theo góc nhìn container.

## Gợi ý trả lời phỏng vấn

> Khi kiểm tra CMP, em gặp lỗi SOPS không lấy được data key. Em đọc stderr và xác định container chưa có age identity, rồi mount private key read-only và truyền SOPS_AGE_KEY_FILE. File gốc render thành công, còn ca thiếu key vẫn fail với stdout rỗng.

## Bằng chứng / nơi đối chiếu

[Các testcase CMP](../cmp-test-cases.md).

[Quay lại danh mục](README.md)
