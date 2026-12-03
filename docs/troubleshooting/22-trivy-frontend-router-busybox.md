# 22. Trivy tiếp tục chặn frontend sau bản vá dependency đầu tiên

- **Nhóm:** CI và bảo mật.
- **Trạng thái:** Đã vá đủ theo policy và full PR CI đạt.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Source gate phát hiện React Router HIGH; nâng6.30.6→7.18.3 hết finding ban đầu nhưng còn advisories khác. Sau đó image gate báo BusyBox packages có bản vá.

## Nguyên nhân và mức độ chắc chắn

Một version sửa được một advisory không bảo đảm hết tất cả finding. Source dependency và OS trong image là hai inventory khác nhau.

## Cách debug và khắc phục đã thực hiện

1. Đọc artifact exact SHA, advisory và FixedVersion thay vì chỉ nâng major tùy ý.
2. Nâng react-router-dom/router tới 7.18.7 và cập nhật lockfile, test React/Node compatibility rồi scan lại.
3. Đối chiếu Alpine APKINDEX, nâng busybox/busybox-binsh/ssl_client từ 1.37.0-r31 lên ít nhất r32 trong image.
4. Chạy full PR CI cả source và image; giữ UID 101, không thêm ignore/suppression để xanh giả.

## Kết quả đã xác minh và giới hạn

Run46938853397 đạt full gates; năm application images có0 HIGH/CRITICAL trong báo cáo của lần scan đó. Đây là kết quả gắn phiên bản DB/commit, không bảo đảm không có CVE mới về sau.

## Bài học và cách phòng ngừa

Đọc lại báo cáo sau mỗi lần sửa, không dừng ở tests xanh. Security scan có tính thời điểm.

## Gợi ý trả lời phỏng vấn

> Em nâng Router theo advisory đầu tiên nhưng Trivy vẫn báo các lỗi khác. Em đối chiếu từng finding rồi chọn bản vá đầy đủ, sau đó còn vá OS BusyBox trong image. Cuối cùng em xác minh cả source và image gates trên đúng commit thay vì tắt scan.

## Lệnh chẩn đoán, khắc phục và xác minh

### Kiểm dependency tree và bản vá historical

Git Bash tại source; các version dưới đây là bản đã dùng khi debug, không phải cam kết bản mới nhất/sạch mọi advisory hiện tại.

~~~bash
cd /d/blog_app_microservices
npm --prefix blog-client ls react-router-dom react-router
~~~

Nếu tái hiện đúng lỗi historical trên nhánh sửa riêng:

~~~bash
npm --prefix blog-client install --save-exact react-router-dom@7.18.7 &&
npm --prefix blog-client test &&
npm --prefix blog-client run build
~~~

Review cả package.json và package-lock.json, scan lại; không downgrade một revision hiện tại mới hơn chỉ để khớp hồ sơ.

Trong runtime stage frontend, bản vá giữ USER 101 và nâng các package:

~~~dockerfile
RUN apk add --no-cache --upgrade \
    'busybox>=1.37.0-r32' \
    'busybox-binsh>=1.37.0-r32' \
    'ssl_client>=1.37.0-r32'
~~~

Ghép vào lệnh apk hiện có, không bỏ các package fixes khác.

~~~bash
docker build -t blogapp-client:security-review blog-client &&
docker run --rm --network none --entrypoint apk \
  blogapp-client:security-review info -v busybox busybox-binsh ssl_client
trivy image --scanners vuln --severity HIGH,CRITICAL \
  --exit-code 1 blogapp-client:security-review
~~~

**Đạt:** dependency inventory đúng version, test/build và full CI policy đạt trên exact SHA. Có finding mới phải xử lý tiếp; không thêm ignore để ép kết quả cũ.

## Vấn đáp dự phòng: xử lý security gate mà không nới policy

**Vì sao sửa Router rồi vẫn fail?** Bản đầu chỉ hết advisory đầu tiên; báo cáo mới còn advisory khác. Cần đọc lại inventory và FixedVersion của toàn bộ finding thuộc policy.

**Source scan và image scan khác nhau thế nào?** Source nhìn dependency/config trong repo; image còn có OS packages và runtime. Test ứng dụng pass không loại trừ BusyBox/openssl trong image có vulnerability.

**Có thể chỉ rerun cho xanh không?** Retry hợp lý với lỗi network có bằng chứng; finding bảo mật cần bản vá, rebuild và rescan. Không dùng ignore/suppression hoặc thay threshold để che finding trong case này.

**Kết quả đủ để kể?** Đã có full PR CI trên exact SHA và báo cáo năm application images không có HIGH/CRITICAL theo policy ở thời điểm đó. Không kể thành “không có vulnerability” hoặc bảo đảm kết quả không đổi khi scanner DB cập nhật.

**Khi nào dùng câu chuyện này?** Khi người phỏng vấn hỏi DevSecOps, supply chain hoặc vì sao pipeline nhiều gates. Không cần học thuộc các số version/CVE; nhớ quy trình đọc báo cáo → vá đúng inventory → test/build → scan lại → release gắn SHA.

## Bằng chứng / nơi đối chiếu

[Nhật ký review metrics và Trivy](../monitoring-dev.md); [full PR CI](https://github.com/Vinh5905/blog_app_microservices/actions/runs/46938853397).

[Quay lại danh mục](README.md)
