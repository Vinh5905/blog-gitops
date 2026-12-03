# 33. Helm Windows không đọc được đường dẫn /tmp của Git Bash

- **Nhóm:** Helm và Windows.
- **Trạng thái:** Đã sửa đường dẫn, render thành công.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Helm báo không mở được /tmp/tmp.../loki-values.yaml dù Python đã tạo file.

## Nguyên nhân và mức độ chắc chắn

mktemp trả đường dẫn MSYS nhưng helm.exe dùng đường dẫn Windows. Không phải mọi executable/argument đều được Git Bash chuyển đổi giống nhau.

## Cách debug và khắc phục đã thực hiện

1. Chuyển path bằng `cygpath -m` trước khi truyền vào Helm -f.
2. Với Python Windows, truyền directory tương ứng khi đọc file tạm.
3. Với Docker bind mount, dùng source Windows và kiểm soát MSYS path conversion để target Linux không bị đổi sai.
4. Render/validate lại trong thư mục tạm.

## Kết quả đã xác minh và giới hạn

Loki render đạt một replica và PVC gp3 10Gi. Alloy/Tempo dùng cùng quy ước host path trong các bước sau.

## Bài học và cách phòng ngừa

Phân biệt path host, path shell và path container; không chép fixture vào repo chỉ để né path conversion.

## Gợi ý trả lời phỏng vấn

> File values có thật nhưng Helm Windows không mở được path /tmp của Git Bash. Em chuyển bằng cygpath -m và tách host path với container path. Render thành công mà không đổi YAML ứng dụng.

## Lệnh hoặc cấu hình tham khảo

```bash
values_win=$(cygpath -m "$ops_dir/values.yaml")
```

Truyền `"$values_win"` vào `helm ... -f`. Biến ops_dir phải còn trỏ đúng thư mục tạm trong session hiện tại.

## Bằng chứng / nơi đối chiếu

Output Loki PASS và các khối render trong phiên làm việc.

[Quay lại danh mục](README.md)
