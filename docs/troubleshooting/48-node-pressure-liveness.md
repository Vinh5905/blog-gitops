# BlogApp dev — 12 container restart cùng worker

Ngày 18/12/2026. Tất cả mốc giờ dưới đây theo UTC (giờ Việt Nam cộng 7). Phạm vi gồm namespace ứng dụng và các thành phần platform. Không có số liệu đủ để kết luận không mất request.

## Diễn biến và bằng chứng

| UTC | Quan sát |
|---|---|
| 07:52 | Worker 10.10.10.177 còn 544 MiB MemAvailable, 0,19 major fault/s. |
| 07:53:02 | PR #62 tạo Green PostService cùng worker với Blue. Preview đổi selector. |
| 07:55:09 | Analysis thành công và Rollout dừng chờ duyệt. |
| 07:58 | Còn 161 MiB, khoảng 1.498 major fault/s. Green khoảng 348 MiB với request 256 MiB. |
| 07:58:28–07:59:41 | Khoảng trống scrape 73 giây. Độ tăng counter PSI full chia thời gian cho ra 40,9% memory và 80,6% I/O trên worker 1a. Worker 1b lần lượt 0% và 0,1%. |
| 07:59:51–56 | Events Killing xác nhận liveness thất bại trên 12 Pod cùng worker. |
| 08:02:48 | Chuyển active sang 74d79f5897. |
| 08:05:48 | Blue 77476489b4 về 0. |

Các Pod bị ảnh hưởng gồm hai PostService, UserAuth, Comment, Gateway, frontend, Argo CD server và repo-server, Cluster Autoscaler, EBS CSI node, kube-state-metrics và Prometheus. Kubelet ghi housekeeping 3 giây thay vì 1 giây, ExecSync deadline và TLS EOF. Hai PostService thoát 143. Không thấy OOM kill trong cửa sổ điều tra. Liveness cũ chờ 1 giây, chu kỳ 10 giây, 3 lần lỗi.

**Nguyên nhân trực tiếp** là kubelet restart container sau các lần liveness thất bại. Giả thuyết có bằng chứng mạnh là thiếu RAM khả dụng khiến các trang file bị thu hồi rồi phải đọc lại, gây chờ I/O kéo dài trên node dùng chung. CPU idle vẫn còn. Sysstat ghi iowait trung bình 29,78% ở cửa sổ gần 10 phút. Root gp3 có 3.000 IOPS và 125 MiB/s. CloudWatch thiếu mẫu ExceededCheck nên chưa chứng minh AWS throttle. Không quy nguyên nhân cho nút Promote vì restart xảy ra trước cutover.

## Cách điều tra lại

Lưu sự kiện sớm vì Kubernetes không giữ vô thời hạn. Đối chiếu cùng cửa sổ trên hai worker, kiểm tra cả các namespace ngoài ứng dụng và độ mới của mẫu.

~~~bash
k get events -A --field-selector reason=Killing --sort-by=.lastTimestamp
~~~

~~~bash
k get pods -A -o wide --sort-by=.spec.nodeName
~~~

~~~bash
k describe nodes | grep -A 8 'Allocated resources:'
~~~

Trên worker liên quan qua SSM, thay mốc thời gian theo sự cố.

~~~bash
sudo journalctl -u kubelet --utc --since '2026-12-18 07:56' --until '2026-12-18 08:01'
~~~

~~~bash
sudo journalctl -k --utc --since '2026-12-18 07:56' --until '2026-12-18 08:01'
~~~

Đối chiếu node_vmstat_oom_kill, major faults, MemAvailable, CPU iowait, PSI full, disk read và queue length. Khi Prometheus cũng bị restart, kiểm tra sysstat và CloudWatch. Không coi khoảng trống dữ liệu là 0.

## Thay đổi và cách hoàn nguyên

PR #63 bổ sung cấu hình bật riêng từng service. Ưu tiên tách các Pod cùng app theo hostname và cân bằng tổng số Pod của năm ứng dụng. Hai quy tắc mềm cho phép xếp chung node khi cần. Không đảm bảo mỗi AZ một Pod hoặc tự dời Pod đang chạy. Request backend 384Mi và Gateway 320Mi dựa vào P95 sáu giờ tải nhẹ, frontend giữ 64Mi. Giữ CPU, startup và limit. Readiness timeout 2s, liveness timeout 3s với 5 lần lỗi. Đổi lại kubelet có thể phát hiện treo chậm hơn.

PR #64 thêm [dashboard](https://grafana-dev.todicode.tech/d/blogapp-node-pressure-dev) và sáu cảnh báo. Năm chỉ số node bao phủ cả control plane, restart chỉ đếm container blogapp-dev còn ghép được với kube_pod_info. Kiểm tra từng rule trong node-pressure.yaml. Các ngưỡng là điểm bắt đầu cho dev. Route Slack dùng nhãn environment=dev và namespace=blogapp-dev. Không tạo lỗi nhân tạo để gửi tin Slack. Cảnh báo phát sinh từ tải thật trong lúc triển khai.

Nếu Green lỗi, giữ Blue và revert thay đổi values của riêng service qua PR. Sau cutover, revert có thể tạo revision mới cần test và duyệt lại. Không hoàn nguyên helper khi các service vẫn dùng nó. Nếu cần gỡ monitoring, review diff, revert PR monitoring và kiểm tra tài nguyên dư vì prune có thể tắt. Không tắt liveness toàn cụm.

## Nghiệm thu từng service

Đối chiếu đúng SHA sau merge, chờ ba Job Flyway và kiểm tra hash active/preview trước khi thử. Các lần duyệt sử dụng pause BlueGreenPause của controller qua status với điều kiện resourceVersion. Không bật auto-promotion. Kiểm tra Pod mới Ready và chưa restart, EndpointSlice đúng revision, RAM khả dụng trên 400 MiB, PSI full 2 phút dưới 5% memory và 10% I/O tại thời điểm duyệt. Các phép kiểm tra này do người vận hành thực hiện trong đợt triển khai, chưa được đưa vào AnalysisTemplate. Phân tích tự động chỉ đo scrape readiness.

| PR / merge | Service | Blue → Green | Cutover UTC | Blue về 0 UTC | Analysis |
|---|---|---|---|---|---|
| #63 28451b6 | PostService | 74d79f5897 → 76f8db7b8 | 09:02:19 | 09:05:19 | 3/3 |
| #65 191b9bd | CommentService | 854f6f8bc8 → 67c6bd866d | 09:08:31 | 09:11:31 | 3/3 |
| #67 c9e6cfb | API Gateway | 7d9c7c4448 → 6dd9ddbb5d | 09:14:19 | 09:17:19 | 3/3 |
| #66 0c4b0fa | UserAuth | 5bd46b59b6 → 5fd4d4696 | 09:21:13 | 09:24:13 | 3/3 |
| #68 b51e7ae | Frontend | 7557d5d787 → f77c456bc | 09:25:32 | 09:28:32 | HTML 200 |
| #69 50565be | PostService kiểm lại | 76f8db7b8 → 65c7db46b | 09:31:50 | 09:34:50 | 3/3 |

## Kết quả, giới hạn và bài học

Ở mỗi lượt, smoke preview đi qua Service của đúng Green. Với Java, kiểm tra signup/login, tạo và đọc bài viết, bình luận, JWT hỏng (401), thao tác khác chủ sở hữu (403) và dọn dữ liệu thử (204). Khi thử Gateway, toàn bộ luồng đi qua Gateway preview. Riêng frontend kiểm HTTP 200 và HTML. Sau mỗi lần chuyển đều chạy scripts/smoke-test.sh từ repo nguồn qua https://dev.blogapp.todicode.tech. Sáu lượt HTTPS và năm lượt API preview tạo tổng cộng 22 tài khoản dev, vẫn còn trong RDS. Không thay đổi image digest.

Gateway có đợt HPA 1 → 2 lúc 09:14:36. Trong cửa sổ giữ Blue đã quan sát hai Blue và hai Green Ready, mỗi worker một Pod mỗi revision. Blue về 0 lúc 09:17:19, Green từ 2 về 1 lúc 09:17:51. Không chủ động tạo tải k6, chưa nghiệm thu chuỗi Pending → scale-out.

Sáu panel đều có dữ liệu từ Prometheus. Grafana sidecar ghi file dashboard. Alertmanager nhận BlogAppNodeMajorFaults với receiver slack-dev. Counter gửi Slack tăng 0 → 2, counter lỗi bằng 0. Chưa xác minh từng tin trong kênh. Trong thời gian Gateway tăng replica, MemAvailable ở 1b có mẫu 393 MiB, cần tiếp tục theo dõi khả năng chịu tải. Không coi hai worker luôn đủ cho mọi rollout.

### So sánh hai cửa sổ bảy phút

Lấy cực trị xấu nhất giữa hai worker, kết thúc lúc 08:00 và 09:35 UTC. Dùng min_over_time cho MemAvailable và max_over_time trên rate 2 phút, bước 30 giây cho các counter. Do khác cách tính, kết quả PSI dưới đây khác phép chia counter giữa hai mẫu thô ở đầu hồ sơ.

| Chỉ số | Sự cố | Thử lại #69 |
|---|---:|---:|
| MemAvailable thấp nhất | 161 MiB | 453 MiB |
| I/O PSI full cao nhất | 77,10% | 11,60% |
| Memory PSI full cao nhất | 37,41% | 0,80% |
| Major faults/s cao nhất | 1.660 | 377 |
| Pod có sự kiện restart do liveness | 12 | 0 |

Ví dụ truy vấn cho từng node, chọn đúng giờ kết thúc trong Grafana.

~~~promql
max_over_time((100 * rate(node_pressure_io_stalled_seconds_total[2m]))[7m:30s])
~~~

Lượt cuối Green ở 1a và Blue ở 1b. Cảnh báo major faults ở 1b vẫn có lúc kích hoạt. Không chạy benchmark đồng tải. Các số liệu phản ánh kết quả quan sát sau cả nhóm thay đổi, chưa tách được tác động riêng của từng biện pháp. Lúc 09:35:11, năm Pod Running 0 restart, năm Rollout Healthy, 16 Application Synced/Healthy. Worker 1a chạy Gateway và PostService, 1b chạy frontend, Comment và UserAuth. Tổng request RAM trên hai worker chuyển từ 3208/2288 MiB sang 3080/2928 MiB. Kiểm tra lại sau lần bật dev tiếp theo vì quy tắc mềm phụ thuộc thứ tự scheduling.

### Gợi ý trả lời phỏng vấn

Em khoanh vùng từ 6 Pod ứng dụng sang 12 Pod cùng worker bằng Events. Sau đó em đối chiếu kubelet, major faults và PSI với worker còn lại. Em triển khai từng revision, đo lại cùng cửa sổ, kiểm tra cả API preview và HTTPS sau chuyển traffic. Không lặp lại restart ở lần thử này, nhưng I/O vẫn có đỉnh ngắn và cần đo thêm dưới tải.
