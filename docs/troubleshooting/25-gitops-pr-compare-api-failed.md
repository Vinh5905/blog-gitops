# 25. Job Open dev GitOps PR fail ở GitHub compare API

- **Nhóm:** CI và release.
- **Trạng thái:** Đã phục hồi bằng retry có đối chiếu release.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Publish đã thành công nhưng job tạo PR dừng ở freshness check: gọi compare/source SHA...main exit1, chưa tới bước App token hay tạo PR.

## Nguyên nhân và mức độ chắc chắn

Lệnh API compare thất bại trong lần chạy đó; stderr bị capture nên log không có HTTP status. Gọi lại thành công và trả identical. Không đủ chứng minh token sai, rate-limit hay GitHub outage.

## Cách debug và khắc phục đã thực hiện

1. Xác định bước lỗi trước App token để không xoay credential sai chỗ.
2. Gọi lại compare và xác nhận main vẫn đúng SHA, ahead=0, behind=0 và files rỗng.
3. Rerun riêng failed job, giữ nguyên freshness check và artifacts đã publish.
4. Review PR release chỉ đổi release-values và đối chiếu đủ 8 digest với release artifacts.

## Kết quả đã xác minh và giới hạn

Attempt 3 của run 46941612211 thành công; GitOps PR #12 được tạo với 8 digest khớp. Không bỏ freshness gate để tạo PR nhanh.

## Bài học và cách phòng ngừa

Thông báo tên job không phải root cause. Gate bảo vệ release còn cần giữ khi API phụ thuộc lỗi tạm thời.

## Gợi ý trả lời phỏng vấn

> Job tạo GitOps PR fail nhưng em đọc tới step cụ thể thì thấy nó chết ở compare API trước xác thực App. Em kiểm lại release vẫn current, gọi compare thành công rồi retry riêng job. PR tạo ra được đối chiếu đủ tám digest với artifacts.

## Bằng chứng / nơi đối chiếu

[Nhật ký compare và retry](../monitoring-dev.md); [GitOps PR#12](https://github.com/Vinh5905/blog-gitops/pull/12).

[Quay lại danh mục](README.md)
