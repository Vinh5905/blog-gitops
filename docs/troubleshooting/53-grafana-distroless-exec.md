# 53. Grafana chạy bình thường nhưng kubectl exec không tìm thấy lệnh

**16/12/2026 · Dev · Trước khi snapshot PVC monitoring-grafana.** Cần biết filesystem, lượng dữ liệu và trạng thái SQLite để đối chiếu bản phục hồi khác AZ.

## Gợi ý trả lời phỏng vấn

> Em thấy cả df, ls, du và sh đều báo executable file not found. Grafana vẫn Ready. Em kiểm tra image của đúng container và thấy bản distroless. Em dùng SSM vào worker đang chạy Pod, đối chiếu UID Pod, PV và serial thiết bị trước khi đọc mount của kubelet. Em ghi nhận dung lượng, kiểm SQLite chỉ đọc và tạo riêng một file đánh dấu cho bài DR. Khi phục hồi, em dùng Pod Python chỉ đọc trên volume mới để so checksum và kiểm tra SQLite.

## Chẩn đoán

OCI runtime báo `exec: "df": executable file not found in $PATH`. Kubelet đã nhận yêu cầu exec. Riêng lỗi này chưa đủ kết luận image là distroless. Loại trừ chọn nhầm sidecar và kiểm tag trước. Nếu lỗi là Forbidden, TLS timeout hoặc FailedMount thì xử lý theo lớp tương ứng.

Trên control plane, dùng `k` trỏ đúng kubeconfig dev.

~~~bash
k config current-context
~~~

~~~bash
k -n monitoring get pods -l app.kubernetes.io/name=grafana -o wide
~~~

~~~bash
k -n monitoring get pod "$GRAFANA_POD" -o jsonpath='{range .spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'
~~~

Đặt `GRAFANA_POD` bằng tên Pod đang Ready vừa tìm được trước khi chạy lệnh trên. Container `grafana` dùng `docker.io/grafana/grafana:13.3.2-distroless`. Hai sidecar có filesystem riêng. Không giả định chúng mount cùng PVC. Không cài thêm shell vào container đang phục vụ.

## Xác minh mount mà không đổi image

~~~bash
k -n monitoring get pod "$GRAFANA_POD" -o jsonpath='{.spec.nodeName}{" "}{.metadata.uid}{"\n"}{range .spec.volumes[*]}{.name}{" "}{.persistentVolumeClaim.claimName}{"\n"}{end}'
~~~

~~~bash
PV=$(k -n monitoring get pvc monitoring-grafana -o jsonpath='{.spec.volumeName}') && k get pv "$PV" -o custom-columns=PV:.metadata.name,EBS:.spec.csi.volumeHandle,FS:.spec.csi.fsType
~~~

Dùng SSM được cấp quyền trên đúng worker. Gán `POD_UID` và `PV` từ kết quả trên trong phiên worker. Đường dẫn dưới đây theo kubelet của dev, thay đổi khi Pod được tạo lại.

~~~bash
M="/var/lib/kubelet/pods/${POD_UID:?}/volumes/kubernetes.io~csi/${PV:?}/mount"
~~~

~~~bash
sudo mountpoint -q "$M" && sudo findmnt --mountpoint "$M" && sudo lsblk -ndo SERIAL "$(sudo findmnt -no SOURCE --mountpoint "$M")"
~~~

Dừng nếu serial NVMe sau khi bỏ dấu gạch nối không khớp EBS ID. Không mount lại thiết bị đang dùng, không sửa quyền hoặc chép database đang ghi bằng cp.

~~~bash
sudo df -hT "$M" && sudo du -sh "$M" && sudo ls -lh "$M/grafana.db"
~~~

Kết quả thực tế là ext4, 2 GiB, dùng 56 MiB, grafana.db khoảng 2,5 MiB. Python SQLite mode=ro trả quick_check OK, 4 datasource, 1 user, 0 dòng trong bảng dashboard. Không suy diễn mất dashboard từ một bảng trống. Cần đối chiếu cơ chế provisioning và API Grafana.

## Nếu bị hỏi sâu

**Tại sao không dùng kubectl debug ngay?** Có thể dùng image chẩn đoán được phê duyệt, nhưng phải kiểm tra quyền và mount thực tế. Chia sẻ network hoặc process namespace không tự động chia sẻ mọi volume mount.

**Giới hạn của cách này?** Truy cập worker có quyền rộng. Chỉ dùng khi được cấp quyền, giới hạn vào đúng mount. Khi kiểm tra bản phục hồi, ưu tiên Pod tạm không có token API, mount read-only. Xóa marker theo checksum sau bài lab. Xem [lỗi attach tiếp theo](49-ebs-csi-attach-403.md).
