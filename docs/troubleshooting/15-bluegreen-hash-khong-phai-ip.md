# 15. Port-forward preview thất bại vì dùng Rollout hash làm hostname

- **Nhóm:** Ứng dụng và release.
- **Trạng thái:** Đã sửa cách truy cập preview.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Đặt `preview_ip=6d956bc874`, SSM port forwarding báo DNS lookup/server misbehaving.

## Nguyên nhân và mức độ chắc chắn

Giá trị previewSelector là label hash của ReplicaSet/Pod template, không phải IP hoặc DNS name. Đặt tên biến preview_ip không biến hash thành một địa chỉ.

## Cách debug và khắc phục đã thực hiện

1. Đọc previewSelector từ Rollout.
2. Tìm Pod bằng app và `rollouts-pod-template-hash` để lấy PodIP, hoặc lấy ClusterIP của Service preview.
3. Dùng địa chỉ thực sự truy cập được từ SSM target với đúng port; tránh dùng DNS Service nếu target host không resolve được cluster DNS.
4. Test preview, sau đó promote theo quy trình.

## Kết quả đã xác minh và giới hạn

Frontend preview được mở để kiểm tra; navbar/CORS được phát hiện và xử lý ở các hồ sơ riêng. Các activeSelector sau promote được người vận hành xác nhận.

## Bài học và cách phòng ngừa

Git SHA, image digest, Rollout hash, PodIP và ServiceIP thuộc các lớp khác nhau. Dùng selector để tra địa chỉ, không dùng hash làm địa chỉ.

## Gợi ý trả lời phỏng vấn

> Em từng dùng nhầm preview hash làm IP khi mở preview qua SSM. Em nhận ra hash chỉ là selector, tra Pod/Service để lấy địa chỉ thật rồi test bản green trước promote. Từ đó em phân biệt rõ release identity với network endpoint.

## Bằng chứng / nơi đối chiếu

Lỗi SSM lookup `6d956bc874` và các output active/preview trong lịch sử phiên làm việc.

[Quay lại danh mục](README.md)
