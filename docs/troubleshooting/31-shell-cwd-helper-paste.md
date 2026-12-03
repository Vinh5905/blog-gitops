# 31. Lệnh shell hỏng vì sai thư mục, thiếu helper hoặc paste cả prompt

- **Nhóm:** Môi trường phát triển.
- **Trạng thái:** Đã sửa cách chạy; cần duy trì quy ước cho mỗi session.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Gặp FileNotFoundError ở sai repo; dev_kubectl not found trong SSM shell mới; syntax error khi paste cả prompt/traceback; hai lệnh dính thành blogapp-devdev_kubectl.

## Nguyên nhân và mức độ chắc chắn

Máy local, automation host và control plane có cwd, executable và shell functions khác nhau. Function không tự đi theo phiên SSM mới; prompt không phải code.

## Cách debug và khắc phục đã thực hiện

1. Xác định máy, shell, pwd và git branch trước khi chạy.
2. Chỉ copy code block, không copy prompt/output/traceback.
3. Khởi tạo lại helper dev_kubectl hoặc k trong đúng session.
4. Chạy từng khối và chờ prompt trở lại, tránh paste vào lệnh đang dở.

## Kết quả đã xác minh và giới hạn

Các bước Ansible/kubectl và triển khai tiếp tục được. Đây là nhóm lỗi thao tác, không tự chứng minh cluster có vấn đề.

## Bài học và cách phòng ngừa

Runbook phải nêu nơi chạy và điều kiện đầu vào. Không thay source để chữa cwd hoặc shell function.

## Gợi ý trả lời phỏng vấn

> Khi làm với nhiều shell, em từng chạy sai host và thiếu hàm kubectl. Em chuẩn hóa hướng dẫn local/automation/control plane, kiểm cwd và chỉ copy khối lệnh. Nhờ vậy em tránh nhầm lỗi shell thành lỗi hạ tầng.

## Bằng chứng / nơi đối chiếu

Output FileNotFoundError, dev_kubectl not found và prompt dính trong phiên làm việc.

[Quay lại danh mục](README.md)
