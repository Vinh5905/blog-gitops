# 28. Không thấy workflow sau push: phân biệt trigger, job filter và trễ GitHub

- **Nhóm:** CI và release.
- **Trạng thái:** Đã phân biệt trigger/filter và hoàn tất CI liên quan.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Push code nhưng chưa thấy run/checks hoặc các job nặng bị skip; từng nghi bộ lọc docs làm mất cả workflow.

## Nguyên nhân và mức độ chắc chắn

Có ba tình huống: GitOps CI chỉ chạy khi có PR vào main; source CI lọc docs trong job sau khi workflow đã tạo; ở source PR #17 còn có bối cảnh sự cố Actions/Webhooks của GitHub. Không quy một nguyên nhân cho mọi lần.

## Cách debug và khắc phục đã thực hiện

1. Đọc trigger, event, ref và head SHA của đúng workflow.
2. Phân biệt không có run với run có job bị skip; kiểm classifier trên diff thật.
3. Đối chiếu GitHub Status và tìm run đúng SHA, không lấy check của head cũ.
4. Khi được phép, dispatch một lần nếu workflow hỗ trợ; manual run thiếu Sonar không thay được full PR checks.

## Kết quả đã xác minh và giới hạn

Full PR run 46938853397 đạt. Docs-only main run 46698134621 skip test/build/publish đúng policy. GitOps PR #19–21 đã có Helm render gate.

## Bài học và cách phòng ngừa

Debug theo event → workflow → job condition → artifact; không xóa bộ lọc docs khi lỗi ở trigger hoặc dịch vụ.

## Gợi ý trả lời phỏng vấn

> Em gặp push mà không thấy CI. Em tách trigger của repo GitOps khỏi job filter của source, kiểm exact SHA và trạng thái GitHub. Em không sửa workflow theo phỏng đoán hoặc lấy manual run thiếu gates làm bằng chứng đủ để merge.

## Bằng chứng / nơi đối chiếu

[Nhật ký GitHub CI](../monitoring-dev.md); [GitOps workflow](../../.github/workflows/gitops.yml).

[Quay lại danh mục](README.md)
