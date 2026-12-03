# 13. Session Manager Standard_Stream không mở được và Run Command timeout

- **Nhóm:** Kubernetes và AWS.
- **Trạng thái:** Đã phục hồi sau reboot worker; nguyên nhân cụ thể chưa xác định.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Start-session tạo SessionId rồi báo `Plugin with name Standard_Stream not found`; Run Command chuyển Pending → TimedOut, stdout/stderr rỗng.

## Nguyên nhân và mức độ chắc chắn

SSM không mở được session hoặc thực thi/trả kết quả bình thường trên worker. Lỗi có thể liên quan tài nguyên hoặc Agent nhưng không có số liệu trước reboot. Không có bằng chứng thiếu Session Manager plugin local; client đã khởi tạo được phiên.

## Cách debug và khắc phục đã thực hiện

1. Thử Run Command để đọc tài nguyên mà không cần shell tương tác.
2. Ghi lại invocation `9abe3ab6-9e88-433d-bf71-6e108d1e8a6f`; không coi TimedOut là đã thực thi xong chẩn đoán.
3. Đọc EC2 checks và console từ phía AWS, độc lập SSM.
4. Sau cordon/reboot riêng worker, thử lại start-session rồi đọc free/df/journal.

## Kết quả đã xác minh và giới hạn

Start-session vào được sau reboot. Disk/inode/RAM sau boot còn đủ; không thể dùng các số liệu sau boot để loại trừ hoặc khẳng định cạn tài nguyên trước đó. Chi tiết timeout delivery/execution chưa được thu qua StatusDetails trong output cũ.

## Bài học và cách phòng ngừa

Không lặp lại send-command vô hạn hoặc cài lại plugin máy cá nhân khi chưa phân biệt client với Agent trên EC2. Có đường chẩn đoán ngoài hệ điều hành bị lỗi.

## Gợi ý trả lời phỏng vấn

> Khi SSM không mở được Standard_Stream, em thử Run Command nhưng cũng timeout. Em chuyển sang API EC2 và console để kiểm tra độc lập, rồi reboot có kiểm soát worker đã cordon. SSM hồi phục, nhưng em vẫn ghi nguyên nhân Agent/tài nguyên là chưa xác định thay vì khẳng định hết RAM.

## Bằng chứng / nơi đối chiếu

Cùng sự cố [worker NotReady](12-worker-notready-reposerver-restart.md); [AWS Standard_Stream](https://repost.aws/knowledge-center/ec2-session-manager-plugin-not-found).

[Quay lại danh mục](README.md)
