# 18. npm build báo vite is not recognized trên Windows

- **Nhóm:** Môi trường phát triển.
- **Trạng thái:** Luồng build đã tiếp tục; thiếu log cài dependencies tại thời điểm lỗi.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

`npm --prefix blog-client run build` không tìm được lệnh vite.

## Nguyên nhân và mức độ chắc chắn

Script gọi executable trong node_modules/.bin nhưng môi trường local chưa có Vite khả dụng. Output cũ không đủ phân biệt chưa npm ci, thiếu devDependencies hay node_modules không đầy đủ.

## Cách debug và khắc phục đã thực hiện

1. Kiểm đúng thư mục frontend và scripts/dependencies trong package.json.
2. Khôi phục dependencies theo lockfile bằng npm ci, bao gồm devDependencies dùng cho build.
3. Chạy lại test/build trước commit.
4. Không cài Vite global để che môi trường repo không tái lập được.

## Kết quả đã xác minh và giới hạn

Các build/frontend CI về sau thành công. Không lưu đủ output lần cài local ban đầu nên không tuyên bố một tùy chọn npm cụ thể là nguyên nhân đã chứng minh.

## Bài học và cách phòng ngừa

Phân biệt thiếu dependency local với lỗi source. Lockfile và npm ci giúp tái lập môi trường.

## Gợi ý trả lời phỏng vấn

> Máy Windows của em từng không tìm được Vite khi chạy npm script. Em kiểm môi trường frontend và dependencies local, dùng lockfile để tái lập build thay vì phụ thuộc cài global. Em chỉ dùng các lần build có log thành công làm bằng chứng.

## Bằng chứng / nơi đối chiếu

Output vite not recognized trong phiên làm việc; source CHANGELOG ghi các lần frontend build thành công.

[Quay lại danh mục](README.md)
