# 24. Publish image lên GHCR lỗi EOF sau khi các gate đã xanh

- **Nhóm:** CI và release.
- **Trạng thái:** Đã phục hồi bằng retry failed jobs.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Main CI run 46941612211 attempt 1 login GHCR và push/sign gateway thành công, nhưng docker push userauthservice trả EOF; release artifact chưa hoàn chỉnh.

## Nguyên nhân và mức độ chắc chắn

Lỗi kết nối trong bước push. Log không đủ chứng minh GitHub outage hoặc code image lỗi; các gates trước đó đã đạt.

## Cách debug và khắc phục đã thực hiện

1. Đối chiếu exact source SHA, scan artifacts còn hiệu lực và bước nào đã thành công.
2. Không coi một vài digest đã push là một release đầy đủ.
3. Rerun failed jobs, giữ nguồn artifact theo producer IDs thay vì tự suy tên theo attempt mới.
4. Kiểm publish đủ 5 application và 3 migration images và release manifest trước cho GitOps cập nhật.

## Kết quả đã xác minh và giới hạn

Attempt 2 publish application và migration thành công; GitOps PR còn lỗi compare API riêng, xử lý ở file 25. Không sửa code hoặc nới security gates để vượt EOF.

## Bài học và cách phòng ngừa

Retry chỉ hợp lý sau khi xác định preconditions vẫn đúng; cần idempotency và gắn artifacts với source/release.

## Gợi ý trả lời phỏng vấn

> Sau khi gates xanh, publish GHCR lỗi EOF giữa chừng. Em kiểm lại source SHA và artifacts rồi rerun failed jobs. Em không coi partial push là release; chỉ dùng manifest hoàn chỉnh sau khi các digest được publish và kiểm đủ.

## Bằng chứng / nơi đối chiếu

[Nhật ký main CI](../monitoring-dev.md); [run46941612211](https://github.com/Vinh5905/blog_app_microservices/actions/runs/46941612211).

[Quay lại danh mục](README.md)
