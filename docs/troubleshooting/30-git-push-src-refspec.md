# 30. git push báo src refspec does not match any

- **Nhóm:** Terraform và Git.
- **Trạng thái:** Đã sửa nhánh push và đưa thay đổi qua PR.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Commit Traefik nằm trên feat/argocd-auto-sync nhưng push fix/traefik-ingress-status báo `src refspec ... does not match any`.

## Nguyên nhân và mức độ chắc chắn

Branch nguồn trong lệnh push chưa tồn tại local. Commit vẫn nằm trên branch hiện tại; không có bằng chứng remote hỏng.

## Cách debug và khắc phục đã thực hiện

1. Kiểm branch hiện tại và commit vừa tạo.
2. Tạo/chọn đúng branch tại commit cần push hoặc chỉ định ref nguồn/đích có chủ đích.
3. Không reset/xóa commit để chữa tên ref.
4. Mở PR và review đúng diff.

## Kết quả đã xác minh và giới hạn

Thay đổi Traefik được merge và Ingress status được cập nhật trong luồng triển khai sau.

## Bài học và cách phòng ngừa

Git push dùng ref nguồn, không tự đoán branch đang đứng từ tên đích.

## Gợi ý trả lời phỏng vấn

> Em commit trên một nhánh nhưng push bằng tên nhánh khác nên refspec lỗi. Em xác nhận commit vẫn còn, chỉnh đúng branch/ref rồi push qua PR, không reset bừa.

## Lệnh hoặc cấu hình tham khảo

```bash
git status --short --branch
git branch --show-current
git log -3 --oneline
```

Xác nhận branch/ref cần push trước khi sửa tên hoặc gửi lại.

## Bằng chứng / nơi đối chiếu

Output commit d56ff2d và lỗi refspec trong phiên làm việc.

[Quay lại danh mục](README.md)
