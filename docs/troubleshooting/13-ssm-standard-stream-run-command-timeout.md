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

## Phân biệt lần tái diễn 11/12 với lần timeout cũ

Ngày 11/12 `start-session` lại tạo SessionId rồi báo Standard_Stream, nhưng **Run Command đã trả được diagnostics**: load cao, RAM available thấp, task block và I/O wait cao. Không kể rằng cả hai đường đều timeout ở lần11/12. Session stream và đường command execution là hai phép thử khác nhau, thành công một đường chưa chứng minh mọi chức năng SSM khỏe.

Trên Git Bash local, kiểm trạng thái managed instance và đúng invocation đã gửi; helper `aws_dev` ở README:

~~~bash
printf 'Verified worker instance ID: '
read -r instance_id
aws_dev ssm describe-instance-information \
  --filters "Key=InstanceIds,Values=$instance_id" \
  --query 'InstanceInformationList[].{Id:InstanceId,Ping:PingStatus,Version:AgentVersion,LastPing:LastPingDateTime}'
printf 'Existing diagnostic command ID: '
read -r command_id
aws_dev ssm get-command-invocation \
  --command-id "$command_id" --instance-id "$instance_id" \
  --query '{Status:Status,Details:StatusDetails,Code:ResponseCode,Output:StandardOutputContent,Error:StandardErrorContent}'
~~~

`Pending`, `Success`, `Delivery Timed Out` và `Execution Timed Out` không cùng nghĩa; đối chiếu StatusDetails và response code thay vì coi stdout rỗng là node không có lỗi. Không tạo thêm lệnh nếu đã có command đang chờ. Các nguyên nhân endpoint/IAM/agent hoặc pressure cần bằng chứng riêng, không đoán từ tên plugin.

Sau recovery worker, SSM shell vào được và lấy số liệu ổn hơn. Liên hệ pressure với lỗi session là tương quan trong sự cố này; chưa chốt nguyên nhân bên trong SSM Agent. Xem [hồ sơ12](12-worker-notready-reposerver-restart.md).

## Gợi ý trả lời phỏng vấn

> Khi SSM không mở được Standard_Stream, em thử Run Command nhưng cũng timeout. Em chuyển sang API EC2 và console để kiểm tra độc lập, rồi reboot có kiểm soát worker đã cordon. SSM hồi phục, nhưng em vẫn ghi nguyên nhân Agent/tài nguyên là chưa xác định thay vì khẳng định hết RAM.

## Bằng chứng / nơi đối chiếu

Cùng sự cố [worker NotReady](12-worker-notready-reposerver-restart.md); [AWS Standard_Stream](https://repost.aws/knowledge-center/ec2-session-manager-plugin-not-found).

[Quay lại danh mục](README.md)
