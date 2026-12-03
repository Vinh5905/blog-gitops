# 21. Gateway route test sai cổng backend thử nghiệm

- **Nhóm:** CI và bảo mật.
- **Trạng thái:** Đã sửa và kiểm năm Gateway tests.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Gateway route verification thất bại trong PR CI, làm backend aggregate gate fail và các bước phụ thuộc không chạy.

## Nguyên nhân và mức độ chắc chắn

Route test chưa dùng đúng port thực tế của server test. Khi test framework chọn port động, hardcode hoặc dùng giá trị khác làm request không đến backend mock đúng.

## Cách debug và khắc phục đã thực hiện

1. Tìm job verify đầu tiên lỗi thay vì chỉ nhìn Backend test gate/Sonar gate tổng hợp.
2. Đối chiếu port server test thực sự bind và target URI trong route.
3. Cho route test dùng cổng thực tế do test setup cung cấp.
4. Chạy lại test Gateway rồi full backend gate.

## Kết quả đã xác minh và giới hạn

Năm Gateway tests đạt trên Java 17 trong bản sửa17/11. Không coi lỗi aggregate gate là thêm một root cause độc lập.

## Bài học và cách phòng ngừa

Integration test cần wiring đúng endpoint và vòng đời server; không tăng retry để che route sai cổng.

## Gợi ý trả lời phỏng vấn

> Gateway test của em lỗi vì route không dùng đúng cổng server test. Em truy về job verify gốc, sửa wiring theo port thực tế rồi chạy lại Gateway và gate tổng. Em phân biệt nguyên nhân với các job fail dây chuyền.

## Bằng chứng / nơi đối chiếu

Source CHANGELOG mục Fix migration PR CI findings,17/11.

[Quay lại danh mục](README.md)
