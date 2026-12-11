# MySQL hết kết nối khi blue và green cùng chạy

Cập nhật 12/12/2026, giờ Việt Nam. Đã xác minh nguyên nhân và kiểm bản cấu hình đề xuất trong chart tạm; chưa triển khai bản sửa connection pool lên cluster, chưa nghiệm thu promote.

## Bối cảnh và ảnh hưởng

Dev dùng RDS MySQL db.t4g.micro, ba backend truy cập cùng DB instance qua các database/user riêng. Mỗi backend có một replica active; đợt blue-green đang pause còn thêm một replica preview. Khi bật dev, backend khởi động đồng thời; UserAuth preview CrashLoopBackOff dù RDS đã available và các node đã Ready.

Log gốc có `java.sql.SQLNonTransientConnectionException: Too many connections`. Hibernate tiếp tục báo không xác định được dialect vì không lấy được JDBC metadata; cần xử lý lỗi kết nối gốc trước. Không coi thông báo dialect là bằng chứng thiếu cấu hình dialect.

## Bằng chứng đã kiểm

- RDS parameter group in-sync; CloudWatch DatabaseConnections đạt khoảng 58 trong nhiều phút.
- Truy vấn đọc trực tiếp lúc 00:04:31 ngày 12/12/2026: `@@max_connections=60`, `@@wait_timeout=28800`.
- Danh sách session chỉ lấy ID/user/host/database/command/time và trạng thái transaction, không lấy query text: Post khoảng 20, Comment khoảng 20, UserAuth khoảng 10 kết nối. Không thấy session từ worker 10.10.11.202 đã reboot để có căn cứ dọn session treo.
- SSM 2fa74d34-60f9-474b-8a69-ed3ad43ef1f4: active backend Ready, riêng UserAuth preview 0/1. SSM a320c374-40e5-4bd6-8d49-4a33856c5c6d: bốn job Java có ít nhất một target up=1, web GET 200, monitoring readiness 200; các kiểm tra này không chứng minh preview đã đạt smoke test.
- Truy vấn DB dùng tunnel SSM qua automation và TLS kiểm chứng CA/hostname RDS. Tunnel đã đóng; không đưa credentials vào source, SSM command hoặc output. Không KILL session hoặc tăng max_connections.

## Nguyên nhân và ngân sách kết nối

HikariCP mặc định maximumPoolSize=10; khi không cấu hình minimumIdle, giá trị này bằng maximumPoolSize. Ba service x hai phiên bản x 10 tạo nhu cầu tối đa 60 kết nối, chưa chừa phần quản trị/migration/RDS. Việc mỗi service dùng database riêng không tạo giới hạn kết nối riêng cho DB instance.

Đề xuất cho dev: tối đa 5 kết nối mỗi Pod, minimumIdle=1. Sau khi cả hai phiên bản cùng dùng cấu hình mới, tổng pool ứng dụng tối đa là 3 x 2 x 5 = 30. Trong lần chuyển đầu, blue cũ còn pool 10 và green mới pool 5, tổng tối đa 45; vẫn cần quan sát kết nối ngoài các pool này. Đây là cấu hình khởi đầu theo ngân sách dev, chưa phải kết quả tối ưu bằng load test. HPA tăng replica hoặc thêm service cần tính lại toàn bộ ngân sách.

## Cách triển khai đề xuất

1. Thêm database.pool.maximumPoolSize/minimumIdle vào charts/blogapp/values.yaml; truyền qua SPRING_DATASOURCE_HIKARI_MAXIMUMPOOLSIZE và SPRING_DATASOURCE_HIKARI_MINIMUMIDLE trong env của container app tại backend-rollouts.yaml.
2. Đặt env pool bên ngoài điều kiện tracing.enabled để tắt Java Agent vẫn giữ giới hạn DB. Đặt vào Pod template để thay đổi tạo revision green mới; sửa riêng ConfigMap envFrom không tự cập nhật environment của process đang chạy.
3. Kiểm Helm lint/render cho tracing bật và tắt, đồng thời kiểm giá trị override. Bản đề xuất đã render thành công trong chart tạm: ba backend có pool env đúng, năm Rollout có scaleDownDelaySeconds=180. Chưa sửa code nguồn thay người vận hành trong bước hướng dẫn này.
4. Trước merge, đối chiếu active selector, Service endpoints và readiness, rồi thu hồi các preview cũ bằng abort có kiểm soát. Các Job Flyway là PreSync; nếu MySQL còn bão hòa, migration có thể hết deadline trước khi Rollout mới được áp dụng. Cần kiểm chứng số kết nối giảm trước khi bắt đầu sync mới. Chưa thực hiện abort trong hồ sơ này.
5. Merge/sync, chờ migration hoàn thành, green đúng revision Ready và kiểm pool thực tế. Chạy smoke preview và gateway preview, sau đó mới promote theo thứ tự backend rồi gateway. Sau chuyển traffic, chờ scale-down delay rồi xác nhận ReplicaSet cũ về 0.

Thay đổi pool dùng image digest hiện có, không phụ thuộc việc publish lại image của source CI. Pipeline source request logging đang lỗi ký Sigstore/Rekor là một sự cố khác.

## Kiểm tra sau triển khai

Trong shell control plane có helper k:

```sh
k -n blogapp-dev get rollouts.argoproj.io -o 'custom-columns=NAME:.metadata.name,PHASE:.status.phase,ACTIVE:.status.blueGreen.activeSelector,PREVIEW:.status.blueGreen.previewSelector'
k -n blogapp-dev get pods
k -n blogapp-dev get jobs
```

Đọc env của đúng Pod preview mới, không dùng Pod active cũ để kết luận bản sửa chưa vào:

```sh
# Thay TEN_POD_PREVIEW bằng Pod có hash đúng previewSelector vừa đọc.
k -n blogapp-dev exec TEN_POD_PREVIEW -c app -- printenv SPRING_DATASOURCE_HIKARI_MAXIMUMPOOLSIZE SPRING_DATASOURCE_HIKARI_MINIMUMIDLE
```

Kỳ vọng hai dòng 5 và 1. Kiểm thêm metric pool khi đã scrape để xác nhận ứng dụng thực sự bind cấu hình:

```promql
max by (application, pod) (
  hikaricp_connections_max{namespace="blogapp-dev"}
)
```

Green mới kỳ vọng max=5; active cũ có thể vẫn max=10 trước promote. Theo dõi DatabaseConnections và lỗi getConnection/timeout trong suốt smoke và sau chuyển traffic. Năm Rollout Ready không thay thế kiểm thử nghiệp vụ và đo DB.

## Gợi ý trả lời phỏng vấn sau khi đã nghiệm thu

Kể theo chuỗi: blue-green làm tăng số pool cùng tồn tại; RDS available vẫn có thể từ chối kết nối khi chạm giới hạn; dùng log SQL gốc và process list để phân biệt bão hòa pool với sai dialect hoặc session treo. Thiết kế lại ngân sách theo tổng service x replica x phiên bản và chừa headroom cho migration/quản trị. Chỉ nhận kết quả đã triển khai và đo được, không biến bản đề xuất này thành kết quả nghiệm thu.

Tham khảo: [HikariCP configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby), [Spring Boot datasource properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html).
