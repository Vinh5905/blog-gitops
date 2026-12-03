# 35. Tempo validate lỗi vì thiếu giá trị cờ config.verify

- **Nhóm:** Helm và observability.
- **Trạng thái:** Đã sửa lệnh; Tempo đã deploy Ready.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Container grafana/tempo:3.1.1 in usage và báo `flag needs an argument: -config.verify`.

## Nguyên nhân và mức độ chắc chắn

Cờ trong phiên bản này cần value rõ ràng; lệnh hướng dẫn chỉ ghi -config.verify. Chưa có bằng chứng tempo.yaml sai.

## Cách debug và khắc phục đã thực hiện

1. Đọc dòng lỗi trước phần usage và đối chiếu CLI đúng version.
2. Đổi thành `-config.verify=true`, giữ config.file và target=all.
3. Validate config trích từ Helm render; container thoát sau kiểm tra.
4. Sau PR #21, xử lý lỗi repo-server riêng rồi sync Tempo.

## Kết quả đã xác minh và giới hạn

Native verify và diff check đạt. Tempo sau đó 1/1 Running, PVC 10Gi Bound, Application Synced/Healthy trên worker 1b. Trace ứng dụng chưa được nghiệm thu.

## Bài học và cách phòng ngừa

Tách lỗi tham số CLI, lỗi cấu hình và lỗi runtime.

## Gợi ý trả lời phỏng vấn

> Validate Tempo fail ngay ở tham số CLI. Em đọc lỗi thiếu giá trị flag và sửa thành config.verify=true, không đổi YAML theo phỏng đoán. Sau validate, em kiểm riêng Pod/PVC để xác nhận deployment.

## Lệnh hoặc cấu hình tham khảo

```bash
-config.file=/conf/tempo.yaml -target=all -config.verify=true
```

Đây là phần arguments cho image Tempo 3.1.1 trong lệnh Docker đã mount config đúng; không phải một lệnh shell đứng riêng.

## Bằng chứng / nơi đối chiếu

[GitOps PR #21](https://github.com/Vinh5905/blog-gitops/pull/21); [Tempo CLI](https://github.com/grafana/tempo/blob/v3.1.1/cmd/tempo/main.go).

[Quay lại danh mục](README.md)
