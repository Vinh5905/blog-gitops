# 14. Init:0/1, migration timeout và Rollout quá deadline vì image pull chậm

- **Nhóm:** Kubernetes và AWS.
- **Trạng thái:** Workload đã phục hồi; nguyên nhân mạng cụ thể chưa được chốt.
- **Mốc:** lịch sử đầu tháng 12 và lần tái diễn 11/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

Postservice Degraded/ProgressDeadlineExceeded; Pod Init:0/1, init rds-truststore chưa có container ID. Events liên tục Pulling; containerd ghi context canceled.

## Nguyên nhân và mức độ chắc chắn

Image chưa tải/unpack xong nên init chưa được chạy. Curl range từ worker chỉ nhận khoảng 252KB/20s hoặc 0 byte rồi timeout, cho thấy vấn đề tải dữ liệu. Đĩa khi kiểm còn 11Gi; chưa có bằng chứng init script, truststore hay DB gây lỗi này.

## Cách debug và khắc phục đã thực hiện

1. Đọc state và container ID của init, Events rồi journal containerd.
2. Kiểm tra dung lượng, content đang ingest và tốc độ range download để phân biệt tải chậm với image auth/digest không tồn tại.
3. Quan sát MTU/TCP nhưng không kết luận MTU là nguyên nhân chỉ từ MTU 9001.
4. Theo dõi đến khi pull hoàn tất và chờ readiness; sau đó lưu cấu hình kubelet parallel pulls giới hạn 2 cho node mới.

## Kết quả đã xác minh và giới hạn

Pod postservice Ready, năm Rollout Healthy và BlogApp Synced/Healthy. Parallel pulls giúp tránh nhiều image xếp hàng tuần tự; không có bằng chứng nó sửa được tốc độ mạng của một layer. Chưa chốt CDN/NAT/MTU là root cause.

## Bài học và cách phòng ngừa

Init:0/1 không đồng nghĩa code init đã lỗi. Cấu hình ConfigMap kubelet cho node mới không tự cập nhật mọi kubelet đang chạy.

## Gợi ý trả lời phỏng vấn

> Khi postservice kẹt init, em kiểm tra thấy init chưa hề có container ID mà đang chờ pull image. Em đo tốc độ tải và đọc containerd thay vì sửa migration hay DB. Sau khi image về đủ, Pod và Rollout Healthy; em ghi riêng phần tối ưu parallel pulls, không gọi đó là bản vá root cause mạng.

## Lần tái diễn ngày 11/12: không nhầm với lỗi truststore

Sau bản sửa [duplicate alias](41-rds-truststore-init-restart-alias.md), Post preview `845495db76` và UserAuth preview `f596fb9f7` vẫn có lúc `Init:0/1`. Tuy nhiên lần này init restart=0, chưa có container ID/Image ID và Events chỉ ra `Pulling` — **script chưa chạy**, khác init CrashLoop có log keytool.

| Bằng chứng thu được | Cách diễn giải |
| --- | --- |
| Node Ready, CPU/RAM mẫu khoảng 7–8%/59–68% | Không đủ bằng chứng thiếu CPU/RAM là nguyên nhân trực tiếp |
| PodReadyToStartContainers=True, có annotation Calico, `.status.podIP` có lúc còn trống | Không kết luận CNI hỏng chỉ vì cột IP trống |
| `PullImage` Post hoàn thành sau `12m22.063806057s` | Có bằng chứng pull/unpack rất chậm, không phải digest chắc chắn không tồn tại |
| Một content ingest tăng 51.38MB → 54.53MB | Đang có tiến triển; không có timestamp đủ chính xác để gọi đây là phép đo throughput chuẩn |
| `/` 19Gi, dùng 65%, còn khoảng 6.5Gi | Chưa đầy dung lượng; chưa loại trừ vấn đề latency/I/O |
| UserAuth quá 24 phút, `ProgressDeadlineExceeded` | Rollout không đạt tiến độ trong hạn, tên lỗi chưa nói nguyên nhân là code app |
| Worker1b có đúng digest UserAuth trong cache | Có cơ sở chọn node đã có image để recovery preview, không đổi sang image khác |

Log Post có `bytes read=83592780` và `image size=195138577`; hai số không nhất thiết là cùng mẫu số để tính tốc độ vì còn layer cache/compression/unpack. Log `RemoveContainer ... already removing` xuất hiện nhưng chưa chứng minh containerd corruption hay nguyên nhân tải chậm.

Hai migration Job trước đó `DeadlineExceeded` khi chưa chạy xong bước init/pull. Deadline của Job bao gồm cả thời gian chờ trước container Flyway; timeout không tự chứng minh SQL migration đã lỗi. Sau lần sync mới, ba Job đều Complete nhưng không dùng kết quả đó để tuyên bố đường mạng đã được sửa.

## Cây quyết định cần nhớ

~~~text
Pod Init:0/1
  |
  +-- Chưa có container ID, Events Pulling
  |       -> registry/network/cache/unpack trên đúng node
  |
  +-- Init đã start, restart tăng, có log keytool
  |       -> đọc exit/log script; duplicate alias xem hồ sơ 41
  |
  +-- Init Complete, app CrashLoop/không Ready
          -> app logs, config, DB/TLS, probes; không đổ cho pull tiếp
~~~

`ProgressDeadlineExceeded` của Rollout và `DeadlineExceeded` của Job thuộc hai controller khác nhau. Không dùng `kubectl rollout status deployment/...` để kết luận trạng thái một Argo Rollout.

## Lệnh chẩn đoán trước khi thay đổi workload

Trên **SSM control plane**; lấy tên Pod mới nhất theo selector và nhập đúng Pod đang kẹt:

~~~bash
k -n blogapp-dev get pods -l app=userauthservice -o wide
printf 'Pending preview pod: '
read -r pod
k -n blogapp-dev get pod "$pod" \
  -o jsonpath='node={.spec.nodeName}{"\n"}conditions={.status.conditions}{"\n"}init={.status.initContainerStatuses}{"\n"}'
k -n blogapp-dev describe pod "$pod"
k -n blogapp-dev get rollout userauthservice \
  -o jsonpath='phase={.status.phase}{"\n"}preview={.status.blueGreen.previewSelector}{"\n"}active={.status.blueGreen.activeSelector}{"\n"}message={.status.message}{"\n"}'
k -n blogapp-dev get pod "$pod" \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" "}{.image}{"\n"}{end}'
~~~

Trên **worker đang pull**, đối chiếu đúng digest lấy từ Pod spec. Không dùng `crictl pull` lặp vô hạn tạo thêm cạnh tranh với kubelet:

~~~bash
sudo journalctl -u containerd --since '30 minutes ago' \
  --no-pager -n 150
sudo journalctl -u kubelet --since '30 minutes ago' \
  --no-pager -n 100
sudo ctr -n k8s.io content active
df -h /
df -i /
~~~

Lấy `content active` lần hai sau một khoảng ngắn để xem cùng REF có tăng không; REF biến mất có thể là hoàn tất hoặc hủy, phải đối chiếu journal. `context canceled` là pull bị hủy, chưa xác định do timeout, caller hay runtime chỉ bằng một dòng đó.

Trên **worker dự kiến nhận Pod**, kiểm đúng image reference đã đọc từ spec:

~~~bash
printf 'Exact image reference with digest: '
read -r image_ref
sudo crictl inspecti "$image_ref" >/dev/null && \
  printf 'PASS: image đã có trong cache node này\n'
~~~

Cache phải ở chính node nhận; cùng tag trên máy khác không thay thế đúng digest. Kubelet pull policy và registry kiểm metadata cũng có thể ảnh hưởng; có cache không phải cam kết tuyệt đối không cần mạng.

## Recovery đã chọn và điều kiện an toàn

Post được theo dõi đến khi pull xong, init import ba cert và Pod Ready. UserAuth preview còn kẹt trong khi node 1b có đúng image; hướng dẫn recovery là tạm cordon node 1a, **chỉ recreate pending preview** bằng delete graceful, để scheduler chọn node đủ điều kiện đã có cache, rồi trả scheduling về trạng thái ban đầu.

Không xóa active Pod đang phục vụ, không force-delete, không pin AZ vĩnh viễn và không restart containerd toàn node. Phải kiểm preview hash, Pod ownership, node khác còn capacity, không có dữ liệu cục bộ cần giữ và lưu việc node có bị cordon từ trước hay không.

Các bước thay đổi dưới đây là mẫu **cần đi theo từng bước**, không paste cả file thành script. Trước tiên, trên control plane nhập Pod preview đã đối chiếu với selector của Rollout:

~~~bash
preview_hash=$(k -n blogapp-dev get rollout userauthservice \
  -o jsonpath='{.status.blueGreen.previewSelector}')
pod_hash=$(k -n blogapp-dev get pod "$pod" \
  -o jsonpath='{.metadata.labels.rollouts-pod-template-hash}')
pod_ready=$(k -n blogapp-dev get pod "$pod" \
  -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}')
source_node=$(k -n blogapp-dev get pod "$pod" -o jsonpath='{.spec.nodeName}')
was_unschedulable=$(k get node "$source_node" -o jsonpath='{.spec.unschedulable}')
printf 'preview=%s podHash=%s ready=%s node=%s cordonBefore=%s\n' \
  "$preview_hash" "$pod_hash" "$pod_ready" "$source_node" "$was_unschedulable"
~~~

**Dừng nếu Pod đã Ready, hash không phải preview mới, active=preview hoặc chưa xác minh node nhận/cache.** Sau khi preflight đạt và chấp nhận mất output emptyDir của pending Pod này:

~~~bash
k cordon "$source_node"
k -n blogapp-dev delete pod "$pod" --wait=false
k -n blogapp-dev get pods \
  -l "app=userauthservice,rollouts-pod-template-hash=$preview_hash" -o wide
~~~

Chờ Pod thay thế được tạo và bound sang node phù hợp, đọc Events nếu Pending. Nếu sau vài phút chưa bound thì dừng retry, xem scheduler; không delete vòng lặp. Khi hoàn tất hoặc quyết định dừng recovery, **chỉ uncordon nếu chính thao tác này đã đổi node từ schedulable sang cordon**; nếu node đã cordon vì sự cố khác thì giữ nguyên:

~~~bash
if [ "$was_unschedulable" != 'true' ]; then
  k uncordon "$source_node"
fi
k --request-timeout=210s -n blogapp-dev wait pod \
  -l "app=userauthservice,rollouts-pod-template-hash=$preview_hash" \
  --for=condition=Ready --timeout=180s
k -n blogapp-dev get rollouts.argoproj.io
~~~

Giữ các biến trong cùng session và bảo đảm có người theo dõi khôi phục cordon nếu lệnh giữa chừng lỗi. Cordon không bảo đảm node mới sẽ là node mong muốn nếu còn nhiều node phù hợp; phải đọc `.spec.nodeName` của Pod thay thế. Không dùng force để vượt qua kubelet không phản hồi.

**Bằng chứng cuối thực tế:** người vận hành xác nhận cache 1b và sau đó cả năm Rollout đều Paused, preview đúng hash/Ready; smoke preview PASS rồi promote đạt Healthy. Không có output `-o wide` riêng của Pod UserAuth thay thế trong đoạn xác nhận cuối nên không ghi chắc đã chứng minh nó nằm ở1b. Readiness phục hồi và vị trí node là hai bằng chứng khác nhau.

## Phòng ngừa và giới hạn

Kubelet parallel image pulls giới hạn hai đã có cho node mới, giúp giảm hàng đợi nhiều image nhưng không tăng tốc vô hạn một layer. Không tăng deadline tùy ý, đổi MTU hoặc nói NAT/CDN là root cause khi chưa đo đường truyền/packet/flow cụ thể.

Nên theo dõi image size, pull duration, cache khi worker mới khởi tạo và latency/I/O lúc unpack; cân nhắc registry gần workload hoặc pre-pull có kiểm soát nếu dữ liệu đo cho thấy cần. Đây là hướng đánh giá tiếp, không phải các thay đổi đã triển khai trong ca này.

## Bằng chứng / nơi đối chiếu

Output containerd/curl/Pod trong lịch sử phiên làm việc; playbook25-kubelet-config ở repo infra.

[Quay lại danh mục](README.md)
