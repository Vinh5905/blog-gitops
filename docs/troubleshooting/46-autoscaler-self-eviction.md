# 46. Vì sao sau 5 phút worker vẫn còn chạy?

**Dev, 12/12/2026 · Đã tự phục hồi.** [Kết quả nghiệm thu](../cluster-autoscaler.md)

## Cách trả lời khi phỏng vấn

> Em thấy node đã bị cordon nhưng ASG vẫn giữ hai instance ở AZ 1b. Em đối chiếu sự kiện ScaleDown với vị trí pod và phát hiện chính controller đang chạy trên node cần thu hồi. Sau khi được tạo lại trên worker khác, controller tính lại thời gian unneeded. Em theo dõi đến lần đánh giá thứ hai rồi kiểm tra CloudTrail để xác nhận đúng IAM role đã giảm desired capacity. Cuối cùng em kiểm tra trạng thái EC2, số pod sẵn sàng và chạy smoke test HTTPS.

## Phân biệt ba giai đoạn

1. **Kubernetes bắt đầu drain.** Worker 10.10.11.251 chuyển sang Ready,SchedulingDisabled. Sự kiện ScaleDown ghi `pods to reschedule: cluster-autoscaler-cc845855f-mznd2`. Pod này dừng, pod mới có đuôi 6tgx9 chạy trên 10.10.11.202. Lúc này desired của 1b vẫn là 2.
2. **Controller đánh giá lại.** Node trở về Ready. Log mới ghi `unneeded since 2026-12-12 04:21:39.993906657 +0000 UTC`. Khoảng 5 phút sau có ScaleDownEmpty. Mốc 5 phút tính từ lần đánh giá mới. Không cộng máy móc 10 phút delay-after-add vào mỗi lần thử.
3. **AWS kết thúc instance.** Desired đã về 1 nhưng EC2 còn running trong khi ASG báo WaitingForELBConnectionDraining. Chờ activity Successful và EC2 terminated. Node Exporter tạm thời còn 3/4, sau đó về 3/3 và monitoring Healthy.

## Kiểm tra khi tái diễn

Chạy trên control plane. Thu thập events ngay vì pod cũ có thể biến mất trước khi đọc được log.

```sh
k -n kube-system get pods -l app.kubernetes.io/instance=cluster-autoscaler -o wide
k get events -A --sort-by=.metadata.creationTimestamp | grep -Ei 'ScaleDown|cluster-autoscaler|NodeNotSchedulable'
k -n kube-system logs deploy/cluster-autoscaler --since=20m | grep -Ei 'unneeded|may be removed|ScaleDown|DeleteInstances|AccessDenied|failed'
k -n kube-system get cm cluster-autoscaler-status -o yaml
k get pdb -A
k get nodes
```

Trong Git Bash có AWS CLI, thay ID và khoảng UTC khi điều tra lần khác. Lấy tên ASG từ lệnh đầu nếu nhóm đã được tạo lại.

```bash
(
  export AWS_PROFILE=blogapp-dev AWS_DEFAULT_REGION=ap-southeast-1 AWS_PAGER=""
  aws autoscaling describe-auto-scaling-groups --query 'AutoScalingGroups[?starts_with(AutoScalingGroupName, `blogapp-dev-workers`)].[AutoScalingGroupName,MinSize,DesiredCapacity,MaxSize,Instances[].InstanceId]'
  aws autoscaling describe-scaling-activities --auto-scaling-group-name blogapp-dev-workers-1b-74989e8034e5e5038870908b26 --max-items 5 --query 'Activities[].[StartTime,StatusCode,Description]'
  aws ec2 describe-instances --instance-ids i-0979a0a27302a7cc7 --query 'Reservations[].Instances[].State.Name'
  aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventName,AttributeValue=TerminateInstanceInAutoScalingGroup --start-time 2026-12-12T04:20:00Z --end-time 2026-12-12T04:35:00Z --query 'Events[].CloudTrailEvent' --output json
)
```

Đối chiếu `requestParameters.instanceId`, `shouldDecrementDesiredCapacity` và `userIdentity.sessionContext.sessionIssuer.userName`. Dòng “user request” trong ASG không đủ để xác định ai gọi API. CloudTrail có thể xuất hiện trễ, EC2 cũng chỉ giữ thông tin instance đã kết thúc trong thời gian giới hạn.

## Quyết định xử lý

### Nếu hội đồng hỏi vì sao chưa xóa node ngay

| Câu hỏi phản biện | Cách kiểm chứng |
|---|---|
| Cordon xong nghĩa là đã tiết kiệm tiền chưa? | Cordon thay đổi scheduling. Kiểm tra riêng ASG desired, EC2 state và activity. Trong lần này EC2 còn running khi ELB drain. |
| Sao không tự terminate EC2? | Nếu desired còn 2, ASG có thể tạo máy thay thế. Thao tác tay cũng làm mất bằng chứng controller tự giảm capacity. |
| Bằng chứng gì cho thấy controller đổi Pod? | Event cũ ghi tên pod cần di chuyển. Đối chiếu pod mới, worker mới và mốc unneeded mới. Restart count bằng 0 của pod mới không kể lịch sử pod cũ. |
| Vì sao còn 3 pod Alloy khi chỉ có 2 worker? | DaemonSet còn chạy trên control plane. Kiểm tra cột NODE của từng pod. |
| Vì sao không giảm tiếp về một worker? | Hai ASG riêng, mỗi nhóm min 1. Sau khi 1b về 1, cả hai nhóm đều đạt sàn. |

**Bài tính thời gian.** Từ 11:15:51 đến 11:26:45 là khoảng 10 phút 54 giây tới yêu cầu thu hồi trên AWS. Trong đó lần đánh giá mới từ 11:21:40 tới 11:26:45 mất khoảng 5 phút 05 giây. Tổng này chưa bao gồm thời gian ELB drain sau yêu cầu. Không dùng 10 phút 54 giây làm cam kết thời gian cho mọi lần scale-in.

**Điều kiện dừng và điều tra:** nếu pod controller mới không Ready, workload nghiệp vụ Pending hoặc cùng một node liên tục bị chọn rồi bị bỏ qua, chụp events, node placement và log trước khi tác động. Khi ASG đã giảm desired, ưu tiên theo dõi activity đang chạy để tránh gửi yêu cầu thu hồi trùng.

- Nếu controller mới Ready và thời gian unneeded tăng đều, theo dõi hết cửa sổ mới. Lần này không phải sửa IAM, ép xóa node hay giảm desired thủ công.
- Nếu không có tiến triển, kiểm tra log về min size, PDB, pod không có nơi xếp lại và lỗi quyền AWS. Nếu controller chưa Ready, xem sự kiện scheduling của pod mới trước.
- Nếu lặp lại thường xuyên, cân nhắc ưu tiên đặt controller trên worker nền ổn định. Tránh ghim vào IP EC2 thay đổi sau mỗi lần bật dev. Chưa áp dụng thay đổi placement trong lần nghiệm thu này.
