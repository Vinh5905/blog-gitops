# 36. Checkov CI xanh nhưng baseline vẫn có failed checks

- **Nhóm:** CI và bảo mật.
- **Trạng thái:** Gate áp dụng cho tập policy đã chọn; baseline còn findings.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Ảnh baseline infra hiển thị job Success nhưng có 545 passed, 24 failed và 0 parsing errors; dễ nhầm CI xanh nghĩa là không còn findings.

## Nguyên nhân và mức độ chắc chắn

Baseline/report mode và enforce policy có mục tiêu khác nhau. Failed checks là số lượt đánh giá, không phải số tài nguyên độc lập.

## Cách debug và khắc phục đã thực hiện

1. Đọc artifact, scope và Check ID thay vì chỉ nhìn màu job.
2. Ghi baseline, chọn policy enforce; infra dùng CKV_AWS_24/25, GitOps dùng CKV_K8S_16/20/23.
3. Thêm required checks và dùng fixture public SSH để thử gate, không apply fixture lên AWS.
4. Dọn code test cố ý vi phạm khỏi luồng chính sau nghiệm thu; theo dõi findings còn lại trong artifact.

## Kết quả đã xác minh và giới hạn

Infra/GitOps có gate theo tập policy chọn và ruleset. Chưa có bằng chứng mọi finding baseline đã được sửa. PR test từng bị merge nhầm; không có evidence SG fixture đã apply AWS.

## Bài học và cách phòng ngừa

Report, gate và branch protection là ba lớp. CI xanh chỉ bảo đảm điều kiện được enforce.

## Gợi ý trả lời phỏng vấn

> Baseline Checkov của em xanh nhưng vẫn có findings. Em phân biệt report với gate, chọn policy và required checks, rồi dùng public SSH fixture chứng minh gate chặn. Em không nói hạ tầng đã sạch mọi finding.

## Bằng chứng / nơi đối chiếu

Repo infra docs/checkov-baseline-dev.md; [GitOps workflow](../../.github/workflows/gitops.yml).

[Quay lại danh mục](README.md)
