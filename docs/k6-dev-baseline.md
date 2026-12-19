# k6: kiểm tra tải nhỏ qua dev HTTPS

## Bước 11.2 · Đo lại qua Cloudflare

Chạy từ gốc blog-gitops bằng Bash với k6, một tài khoản dev dành cho test và ít nhất một bài đọc được. Dùng [script hiện tại](../tests/k6/blogapp-read.js). Bài đọc gọi login một lần ở setup. Tránh retry liên tục khi gặp 429.

~~~bash
(
  set -eu
  export BASE_URL=https://blogapp-dev.todicode.tech
  read -rp 'Tài khoản dev: ' K6_USERNAME
  read -rsp 'Mật khẩu: ' K6_PASSWORD
  echo
  export K6_USERNAME K6_PASSWORD
  out="$HOME/blogapp-final-acceptance"
  mkdir -p "$out"
  k6 run --vus 1 --duration 30s --summary-export="$out/k6-1vu-$(date -u +%Y%m%dT%H%M%SZ).json" tests/k6/blogapp-read.js
)
~~~

Ghi SHA, thời gian UTC, số worker, replica, checks và p95 từng endpoint ở pha read. Yêu cầu checks 100%, lỗi đọc 0%, có mẫu và p95 dưới 1.000 ms cho từng API user, posts và comments. Dừng nếu setup lỗi hoặc nhận HTML challenge. Không dùng p95 gộp để kết luận từng endpoint đạt. [Phiếu bước 11](https://github.com/Vinh5905/blog-infra/blob/main/docs/final-acceptance-dev.md) ghi cách kiểm HPA và ASG. Các số liệu 12/12 bên dưới có trước lần chuyển hostname.

## Mục tiêu và trạng thái

**Kết quả ngày 12/12/2026.** Tải đọc qua HTTPS sau [nghiệm thu alert](metrics-alert-drill.md). p95 tính trên tổng HTTP request của k6. Mỗi vòng có ba check đọc. Tổng request còn bao gồm hai request ngoài pha đọc.

| VU | Thời lượng | Check đạt | HTTP lỗi / tổng | p95 |
|---:|---:|---:|---:|---:|
| 1 | 30 giây | 81/81 | 0/83 | 53,54 ms |
| 1 | 3 phút | 480/480 | 0/482 | 49,25 ms |
| 3 | 3 phút | 1.425/1.425 | 0/1.427 | 60,32 ms |
| 10 | 3 phút | 4.767/4.767 | 0/4.769 | 65,97 ms |

Xem [lần chạy 15 phút khi promote Gateway](gateway-hpa-bluegreen.md) để đánh giá HPA dưới tải. Các mốc này không xác định throughput tối đa hoặc SLO.

## Nhật ký ba lượt đầu trước khi triển khai HPA

Ngày 12/12/2026: người vận hành đã thêm `tests/k6/blogapp-read.js` và cung cấp kết quả ba lượt live: 1 VU/30 giây, 1 VU/3 phút, 3 VU/3 phút. Đã đọc lại actual script: khớp hợp đồng bên dưới. Không tự động chạy bài này trong PR CI.

Script và hồ sơ nghiệm thu đã được merge qua [PR33](https://github.com/Vinh5905/blog-gitops/pull/33), merge SHA `aa66b9f3524ab2962a268027dfbde904d79e834b`. CI48886346620 trên head936a74b PASS. Sau PR #33 đã nghiệm thu [Blue-Green Analysis](bluegreen-analysis.md).

## Kết quả lượt live đầu tiên: 1 VU / 30 giây

Theo console summary người vận hành cung cấp ngày 12/12/2026:

| Hạng mục | Kết quả |
| --- | --- |
| Vòng lặp hoàn tất / bị ngắt | 27 / 0 |
| Checks | 81/81 thành công, 0 lỗi |
| Request đo đọc API | 81, chia đều 27 cho mỗi endpoint |
| Tổng HTTP requests | 83, gồm thêm login và chọn bài viết ở setup |
| HTTP failure | 0/83; riêng pha đọc 0/81 |
| Tốc độ đọc theo summary | khoảng 2,61 request/giây |
| Thời gian vòng lặp trung bình | 1,13 giây, gồm nghỉ 1 giây |
| p95 user | 54,83 ms |
| p95 posts | 50,00 ms |
| p95 comments | 51,65 ms |
| p95 tổng HTTP | 53,54 ms, gồm cả setup |

Các giá trị cung cấp đáp ứng guardrails của lượt nhỏ. Đây là bằng chứng live về đường API đọc đã kiểm, không phải capacity benchmark hoặc bằng chứng cho mọi API. Chưa có ảnh/số liệu CPU, RAM, Hikari trong cùng cửa sổ test; chưa suy ra mức tải tối đa hoặc headroom tài nguyên. Console không cung cấp release SHA, số lượng bài viết, thời điểm bắt đầu chính xác và nguồn mạng của máy chạy; cần ghi thêm các thông tin đó cho lượt baseline tiếp theo.

Đề xuất tiếp theo: giữ 1 VU, tăng thời lượng lên 3 phút bằng `k6 run --vus 1 --duration 3m tests/k6/blogapp-read.js`, vẫn giữ cách nhập credentials/lưu console bên dưới. Quan sát đồng thời CPU/RAM, request rate, latency, 5xx và Hikari trên Grafana. Lượt 3 phút chưa chạy tại mốc ghi nhận này; chưa tăng số VU, ASG hoặc replicas.

## Kết quả lượt live thứ hai: 1 VU / 3 phút

Người vận hành cung cấp summary và bốn ảnh chụp ngày 12/12/2026. Các trạng thái chưa chạy ở phần trước là mốc lịch sử.

| Hạng mục | Kết quả |
| --- | --- |
| Thời gian / vòng hoàn tất / bị ngắt | 3 phút 0,3 giây / 160 / 0 |
| Checks | 480/480 thành công |
| HTTP failure tổng / pha đọc | 0/482 / 0/480 |
| Số request mỗi endpoint | 160 |
| Tốc độ pha đọc | khoảng 2,66 request/giây |
| p95 user / posts / comments | 52,05 / 45,42 / 45,17 ms |
| p95 tổng HTTP / max tổng HTTP | 49,25 / 125,22 ms |
| Vòng lặp trung bình, gồm nghỉ 1 giây | 1,12 giây |

Ảnh `kubectl top` tại một thời điểm: control plane 10.10.10.15 CPU143m/7%, RAM2379Mi/64%; worker1a 10.10.10.229 CPU149m/7%, RAM2728Mi/73%; worker1b 10.10.11.202 CPU99m/4%, RAM2285Mi/61%. Containers: gateway2m/282Mi, frontend1m/3Mi, Comment3m/378Mi, Post17m/374Mi, UserAuth3m/379Mi. Đây là snapshot, chưa phải peak hoặc trung bình cả lượt; không thể kết luận không có tăng RAM từ một ảnh.

Dashboard HTTP request rate có đoạn gateway khoảng2,66req/s và mỗi backend khoảng0,89req/s, phù hợp ba lời gọi trong mỗi vòng. Không cộng gateway và backend thành lưu lượng người dùng vì cùng request được quan sát ở hai tầng. Đường rate tăng/giảm dần phản ánh truy vấn rate trên cửa sổ `$__rate_interval`, không phải bằng chứng script ramp VU. Biểu đồ 5xx hiển thị0% ở những điểm có giá trị; khoảng trống không tự đồng nghĩa0% hoặc outage.

Đã đọc actual dashboard JSON: p95 là `1000 * histogram_quantile(0.95, sum by (le, application)(rate(http_server_requests_seconds_bucket{namespace="blogapp-dev",uri!~"/actuator.*"}[$__rate_interval])))`. Đây là ước lượng histogram theo cửa sổ ở phía server; k6 tính trên mẫu HTTP tại máy phát tải của cả lượt. Không đòi hai p95 trùng nhau. Ảnh có một điểm CommentService khoảng740ms gần04:48, trước đoạn traffic ổn định của lượt3phút; chưa có thời điểm test chính xác/trace tương ứng nên chưa gán nguyên nhân warm-up, DB chậm hay lỗi instrumentation. Không dùng điểm này làm kết luận p95 toàn lượt3phút là740ms. Cần chọn đúng khoảng thời gian và đối chiếu trace khi điều tra.

Kết luận giới hạn: lượt đọc tải nhỏ đáp ứng checks/guardrails, không có HTTP failure trong482 requests được k6 quan sát; CPU snapshot thấp, RAM worker1a cần tiếp tục theo dõi. Chưa có Hikari active/pending hoặc RDS connections đồng thời; chưa có benchmark tối đa, thử tải ghi, HPA acceptance hay live latency-rule fault test.

Bước kế tiếp được hướng dẫn là 3 VU/3 phút với cùng dataset/account/script, ghi thời điểm UTC và theo dõi tài nguyên/5xx/p95/pool. Đây mới là kế hoạch, chưa chạy; không tăng replica hoặc ASG. Tốc độ kỳ vọng chỉ để đối chiếu khoảng8req/s nếu độ trễ giữ gần hiện tại, không phải cam kết throughput vì script là closed-loop.

## Kết quả lượt live thứ ba: 3 VU / 3 phút

Người vận hành cung cấp console và ảnh tài nguyên. Lượt chạy kết thúc `2026-12-11T22:01:14Z`, tương ứng 05:01:14 ngày12/12/2026 tại Việt Nam. Không có dòng START trong phần output được gửi; không ghi thời điểm bắt đầu là số đo chính xác.

| Hạng mục | Kết quả |
| --- | --- |
| Thời gian / vòng hoàn tất / bị ngắt | 3 phút 1,2 giây / 475 / 0 |
| Checks | 1425/1425 thành công |
| HTTP failure tổng / pha đọc | 0/1427 / 0/1425 |
| Request mỗi endpoint | 475 |
| Tốc độ pha đọc | khoảng7,86req/s, gần2,95lần lượt1VU/3phút |
| p95 user / posts / comments | 65,91 / 57,72 / 55,78ms |
| p95 tổng HTTP / max tổng HTTP | 60,32 / 652,98ms |
| Vòng lặp trung bình, gồm nghỉ1giây | 1,14giây |

Ảnh tài nguyên tại một thời điểm: control plane CPU163m/8%,RAM2611Mi/70%; worker1a10.10.10.229 CPU142m/7%,RAM2710Mi/73%; worker1b10.10.11.202 CPU102m/5%,RAM2369Mi/63%. Containers: gateway6m/288Mi, frontend1m/3Mi, Comment8m/388Mi, Post3m/389Mi, UserAuth5m/390Mi.

So sánh snapshot lượt1VU: worker1a RAM2728→2710Mi,worker1b2285→2369Mi; không có bằng chứng RAM tăng mạnh ở hai ảnh nhưng cũng chưa đủ để kết luận không rò rỉ bộ nhớ. CPU không phải nút thắt tại các thời điểm chụp. Max latency652,98ms là một mẫu chậm, không đồng nghĩa HTTP failure hoặc p95 của cả lượt. Chưa có trace để gán nguyên nhân DB/pool/mạng/GC.

Console kết thúc có gauge vus cuối1,min1,max3 trong khi header xác nhận3VUs/3phút; một mẫu cuối thấp hơn3 khi các VU lần lượt kết thúc không đủ kết luận bài test chỉ chạy1VU. Có475vòng hoàn tất,0vòng bị ngắt.

Ba lượt cung cấp baseline đọc ban đầu với dataset/account hiện tại, chưa chứng minh năng lực tối đa hoặc hành vi ghi/blue-green/HPA. Không cần tiếp tục tăng VU ngay. Bước tiếp theo là xem lịch sử Hikari active/pending/max trong đúng khoảng chạy test, sau đó chốt script/tài liệu để review PR. Grafana có thể chọn cửa sổ UTC11/12/2026 21:57–22:02 (Việt Nam12/12/2026 04:57–05:02) để bao phủ lượt chạy; đối chiếu các series `hikaricp_connections_active`, `hikaricp_connections_pending`, `hikaricp_connections_max` trong namespaceblogapp-dev. Pending0 ở các scrape là tín hiệu không thấy chờ connection ở độ phân giải thu thập, không bảo đảm không từng có chờ rất ngắn giữa các scrape. Nếu metric không có dữ liệu thì chưa kết luận pool khỏe. Chưa nhận bằng chứng Hikari cho lượt này.

## Đối chiếu Hikari sau lượt 3 VU

Người vận hành đã gửi hai ảnh: Raw trả6series và đồ thị khoảng04:53–05:07 giờ hiển thị, bao phủ thời điểm kết thúc test05:01:14 giờViệtNam. Ba series `hikaricp_connections_pending` của UserAuth/Post/Comment đều0; ba series `hikaricp_connections_max` đều5. Trên ảnh đồ thị, các đường quan sát được giữ ở0 và5. Đây là bằng chứng cấu hình giới hạn5 đã hiện trong metrics và không quan sát thấy chờ connection tại các mẫu thu thập trong cửa sổ hiển thị.

`max=5` là giới hạn mỗi pool, không phải số connection đang mở hoặc đang sử dụng. Hai ảnh chưa hiển thị `hikaricp_connections_active`, nên chưa có bằng chứng số connection thực sự bận, mức utilization, tổng RDS connections hoặc giới hạn chịu tải. Không kết luận toàn bộ RDS chỉ có15connections từ ba giá trịmax. Cũng không suy ra không có chờ thoáng qua giữa các scrape hoặc không có memory leak.

Đủ để chốt baseline đọc ban đầu trong phạm vi1–3VU đã kiểm: checks/HTTP failure đạt, CPU snapshot thấp, pending không quan sát thấy ở mẫu và poolmax đúng5. Không tăng tải tiếp trong batch này. Đã kiểm `k6 inspect` trên actual script và `git diff --check`; chuẩn bị hướng dẫn commit/push script cùng hồ sơ nghiệm thu. Các gate PR chờ người vận hành push và assistant mở PR; chưa có kết quả CI cho branch mới.

## Hợp đồng của script

- Mặc định 1 VU, 30 giây. Một vòng gọi tuần tự ba API GET rồi nghỉ 1 giây; đây không phải bộ phát tải cố định 1 request/giây. Tốc độ thực phụ thuộc thời gian trả lời.
- `setup()` đăng nhập một lần bằng tài khoản dev có sẵn, lấy JWT và chọn một ID bài viết hợp lệ từ danh sách bài viết. Các VU dùng lại token trong lượt chạy ngắn này.
- Các API đo: `/api/auth/user`, `/api/post/getAllPosts`, `/api/comment/getComments/{postId}`. Mọi request đi qua gateway bằng HTTPS; không gọi trực tiếp Service preview.
- Cần ít nhất một bài viết có sẵn, được giữ nguyên trong lúc chạy. Nếu DB rỗng, tạo một bài viết thử qua giao diện trước khi chạy. Script không tạo tài khoản, bài viết hay bình luận và không xóa dữ liệu.
- Kiểm HTTP 200 và cấu trúc JSON; thông tin người dùng phải khớp tài khoản đăng nhập. Mỗi endpoint phải thực sự nhận request.
- Tags `phase=read` và `endpoint=user|posts|comments` tách thống kê đo khỏi đăng nhập/chọn bài viết ở setup.
- Guardrails ban đầu: mọi check thành công, không có HTTP failure trong pha đọc, p95 mỗi endpoint dưới 1000 ms. Đây là tiêu chí kiểm tra ban đầu, chưa phải SLO đã được nghiệm thu. Không nới ngưỡng chỉ để có kết quả xanh.
- Timeout từng request 5 giây; không theo redirect. Chấp nhận URL dev cố định hoặc HTTP loopback phục vụ kiểm thử script cục bộ.

## Kiểm tra cục bộ đã thực hiện

Với k6 2.0.0 trên Windows: `k6 inspect` thành công, không có cảnh báo option không hợp lệ. HTTP stub cục bộ xác nhận năm trường hợp: đường thành công exit 0; đăng nhập sai và danh sách bài viết rỗng exit 107 trước pha đọc; Comment API trả 500 hoặc sai cấu trúc JSON exit 99 do check/threshold. Mỗi lượt chỉ POST login một lần; các request còn lại là GET. Kiểm thử stub chạy ngắn 1 giây, không truy cập dev và không chứng minh khả năng chịu tải của ứng dụng thật.

Phát hiện quan trọng: `--summary-export` trên phiên bản đang dùng tạo JSON có `setup_data`, bao gồm JWT script trả về. Không dùng tùy chọn này với script hiện tại. Lưu console summary bằng `tee` vào thư mục tạm ngoài repo; kiểm thử đã xác nhận console không chứa token hoặc mật khẩu fixture. Không bật HTTP debug, không gửi JWT/password vào chat hoặc commit báo cáo chứa thông tin đăng nhập.

## Cách chạy sau khi copy script

Chạy ở Git Bash trên laptop, dùng tài khoản thử nghiệm thông thường của dev. Nhập mật khẩu qua prompt ẩn; không ghi mật khẩu trực tiếp vào lệnh. Không truyền credentials bằng `k6 -e` vì chúng sẽ hiện trong command line.

```bash
cd /d/blog-gitops && (
  set -euo pipefail
  read -r -p 'Dev test username: ' K6_USERNAME
  read -r -s -p 'Dev test password: ' K6_PASSWORD
  printf '\n'
  export K6_USERNAME K6_PASSWORD
  export BASE_URL=https://blogapp-dev.todicode.tech
  export K6_NO_USAGE_REPORT=true
  result_dir=$(mktemp -d -t blogapp-k6.XXXXXX)
  printf 'Report: %s/summary.txt\n' "$result_dir"
  '/c/Program Files/k6/k6.exe' run tests/k6/blogapp-read.js \
    2>&1 | tee "$result_dir/summary.txt"
)
```

Subshell giới hạn vòng đời biến thông tin đăng nhập. `pipefail` giữ kết quả lỗi của k6 khi output đi qua tee. Script kết thúc lỗi nếu guardrail không đạt; kiểm báo cáo và nguyên nhân trước khi chạy lại hoặc tăng tải.

## Đọc kết quả và bước kế tiếp

Ghi lại commit GitOps/image đang active, thời điểm bắt đầu/kết thúc, 1 VU/30 giây, số bài viết và vị trí chạy trên laptop. Giữ dataset ổn định để so sánh các lượt chạy. Request qua Internet gồm ảnh hưởng mạng/gateway; p95 k6 không nhất thiết giống p95 backend trong Prometheus. Thống kê k6 `http_req_duration` cũng không bao gồm mọi chi phí DNS/TCP/TLS, cần xem các chỉ số kết nối khi điều tra.

Đối chiếu summary: checks, HTTP failure, số request và p95 từng endpoint. Quan sát Grafana request rate, 5xx, latency, JVM heap/process CPU, Hikari active/pending/connections và tài nguyên hai worker. Nếu endpoint thiếu request, API lỗi hoặc tài nguyên có dấu hiệu nghẽn thì dừng tăng tải và điều tra trước.

30 giây với một VU chỉ xác minh script và cung cấp mẫu ban đầu; chưa đủ cho capacity benchmark, chọn HPA threshold hay chứng minh latency alert `for: 5m`. Cần kế hoạch baseline dài hơn với workload/dataset rõ ràng sau khi lượt nhỏ đạt. Không tự tăng ASG hoặc replica trong bài này. Trước các bài fault/rollback có rủi ro dữ liệu phải kiểm tra nền backup và phạm vi khôi phục.

Tham khảo: [k6 lifecycle](https://grafana.com/docs/k6/latest/using-k6/test-lifecycle/), [thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/).
