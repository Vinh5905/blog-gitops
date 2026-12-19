# 51. Terraform muốn đưa máy cũ trở lại NLB

## Dấu hiệu

Sau khi API mới đã healthy, plan vẫn báo `1 to add, 0 to change, 0 to destroy`. Resource được thêm là `aws_lb_target_group_attachment.control_plane` trỏ tới máy cũ đã dừng. Nếu apply, NLB có thể có thêm target không phục vụ. Cấu hình lúc đó chưa quản lý target mới trong state chính.

## Chẩn đoán theo ba nguồn

Chạy từ root cluster đã init đúng backend dev và profile default. Các lệnh dưới dùng Git Bash.

```bash
aws sts get-caller-identity --profile default --query Account --output text
```

```bash
terraform output -raw control_plane_instance_id
```

```bash
terraform state show aws_lb_target_group_attachment.control_plane
```

```bash
TG=$(aws elbv2 describe-target-groups --profile default --region ap-southeast-1 --names blogapp-dev-kube-api --query 'TargetGroups[0].TargetGroupArn' --output text)
```

```bash
aws elbv2 describe-target-health --profile default --region ap-southeast-1 --target-group-arn "$TG" --query 'TargetHealthDescriptions[].[Target.Id,Target.Port,TargetHealth.State]' --output table
```

So ID của output, target_id trong state và target healthy trên AWS. Kiểm tra cả root DR vì cùng EC2 không được hai state quản lý. Refresh đơn thuần không thể suy ra rằng một instance mới phải thay mapping của instance cũ.

## Khắc phục

Đóng băng apply, kiểm tra phiên bản S3 và sao lưu cả hai state. Chuyển mapping theo [hồ sơ DR](https://github.com/Vinh5905/blog-infra/blob/main/docs/runbooks/07-control-plane-dr.md). Dùng import ID gồm ARN, instance ID và port 6443. Tránh áp dụng plan cũ hoặc xóa EC2 để hết drift. Sửa Role để inventory Ansible chỉ nhận máy mới. Plan lần hai phát hiện thiếu tag Cluster trên EBS rollback, đã xử lý rồi kiểm tra lại hai root.

## Gợi ý trả lời phỏng vấn

“Em đọc cả địa chỉ resource và target ID trong plan. Con số zero destroy chưa bảo đảm đúng traffic. Em đối chiếu Terraform với AWS, chuyển quyền quản lý rồi kiểm tra hai plan exit 0, duy nhất một target healthy và HTTPS 200. Máy cũ vẫn tắt để tránh hai controller cùng điều khiển hạ tầng.”
