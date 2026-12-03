# 29. Terraform init bị chặn bởi allowed_account_ids

- **Nhóm:** Terraform và Git.
- **Trạng thái:** Đã chọn lại credential và validate thành công.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Terraform init với backend=false báo `AWS account ID not allowed: 925271162060`; account dev dự kiến khác.

## Nguyên nhân và mức độ chắc chắn

Credential được chọn không thuộc account trong allowed_account_ids. Backend=false không bảo đảm mọi kiểm tra AWS/provider đều bị bỏ qua.

## Cách debug và khắc phục đã thực hiện

1. Kiểm AWS identity và profile trước khi chạy Terraform.
2. Chọn đúng profile blogapp-dev; kiểm credential environment có ghi đè lựa chọn mong muốn không.
3. Giữ account guardrail, không thêm account lạ để vượt lỗi.
4. Init/validate lại, rồi mới review plan.

## Kết quả đã xác minh và giới hạn

Người vận hành nhận thông báo init thành công và configuration valid; luồng hai ASG tiếp tục trên account dev.

## Bài học và cách phòng ngừa

Account allowlist đã ngăn thao tác sai môi trường. Không dựa vào prompt terminal để đoán AWS identity.

## Gợi ý trả lời phỏng vấn

> Terraform chặn vì credential của em đang vào account khác. Em kiểm identity, chọn lại profile dev và giữ nguyên account allowlist. Init và validate sau đó đạt; em coi đây là guardrail cần giữ.

## Lệnh hoặc cấu hình tham khảo

```bash
aws sts get-caller-identity --profile blogapp-dev --no-cli-pager
```

Đối chiếu account với cấu hình dev trước plan/apply. Không in access key hay session token.

## Bằng chứng / nơi đối chiếu

Output Terraform Invalid account ID và validate hai ASG trong phiên làm việc.

[Quay lại danh mục](README.md)
