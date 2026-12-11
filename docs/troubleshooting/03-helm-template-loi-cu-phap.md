# 03. Helm template lỗi cú pháp phải làm renderer thất bại

- **Nhóm:** Secrets và CMP.
- **Trạng thái:** Kiểm thử âm đã đạt; không phải outage.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Fixture `broken-test.yaml` chứa `{{` chưa đóng, Helm báo `unclosed action`, renderer trả `rc=1` và `stdout=[]`.

## Nguyên nhân và mức độ chắc chắn

Cú pháp Go template không hợp lệ. Đây là lỗi được chủ động chèn vào chart bản sao để kiểm tra đường thất bại của CMP.

## Cách debug và khắc phục đã thực hiện

1. Giữ file SOPS và key hợp lệ để cô lập lỗi Helm.
2. Sao chép chart vào thư mục tạm trong container.
3. Thêm template hỏng, chạy renderer và kiểm tra exit code cùng stdout.
4. Xóa fixture bằng vòng đời container; không thêm file lỗi vào chart thật.

## Kết quả đã xác minh và giới hạn

Renderer trả lỗi đúng, không báo thành công với một danh sách tài nguyên rỗng. Điều này quan trọng nếu sau này bật prune; không khẳng định test đã chạy prune thật.

## Bài học và cách phòng ngừa

Kiểm tra cả mã thoát và đầu ra, không chỉ nhìn thông báo cuối lệnh shell. Decrypt thành công không đồng nghĩa Helm render thành công.

**Bổ sung từ ca truststore 11/12:** Helm lint/template PASS chỉ chứng minh chart render được theo bộ values đó; không chứng minh logic init idempotent hoặc đã sửa đủ hai template. Lần đầu thiếu migration template vẫn render hợp lệ. Cần kiểm manifest kỳ vọng và thử thực thi script, xem [hồ sơ41](41-rds-truststore-init-restart-alias.md).

## Gợi ý trả lời phỏng vấn

> Em kiểm thử CMP bằng một chart cố tình sai cú pháp. Helm báo đúng vị trí lỗi, renderer trả non-zero và không xuất manifest. Em muốn chứng minh lỗi ở bước render không bị biến thành một lần sync rỗng.

## Bằng chứng / nơi đối chiếu

[Test chart lỗi](../cmp-test-cases.md).

[Quay lại danh mục](README.md)
