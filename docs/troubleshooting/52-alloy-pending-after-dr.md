# 52. Alloy Pending dù worker khác còn RAM

## Bằng chứng

Worker 1a yêu cầu tổng cộng 3696 MiB (99%), worker 1b 1512 MiB (40%). Pod Alloy yêu cầu 128 + 32 MiB. Scheduler báo `1 Insufficient memory` và hai node còn lại không thỏa NodeAffinity. Đây là số liệu requests ở thời điểm kiểm tra. `kubectl top` đo mức dùng thực tế và có thể thấp hơn đáng kể.

## Kiểm tra

Dùng kubectl trong context dev. Nếu dùng SSM có hàm `k`, thay `kubectl` bằng `k`.

```bash
kubectl config current-context
```

```bash
kubectl -n monitoring get pods -l app.kubernetes.io/instance=monitoring-alloy -o wide
```

```bash
POD=$(kubectl -n monitoring get pods -l app.kubernetes.io/instance=monitoring-alloy --field-selector=status.phase=Pending -o jsonpath='{.items[0].metadata.name}')
```

Chỉ tiếp tục bước describe khi có Pod Pending.

```bash
kubectl -n monitoring describe pod "$POD"
```

```bash
kubectl -n monitoring get pod "$POD" -o jsonpath='{.spec.affinity}{"\\n"}{.spec.containers[*].resources.requests.memory}{"\\n"}'
```

```bash
kubectl describe nodes | grep -E '^Name:|Allocated resources:|^  memory '
```

DaemonSet tạo một Pod riêng cho từng node đủ điều kiện. Pod đang chờ được ràng buộc vào 1a. Thêm node mới có thể tạo thêm Pod Alloy riêng trên node mới, vẫn để thiếu chỗ ở 1a.

## Cách xử lý

Đối chiếu requests, placement, PDB và dung lượng node đích. Tạm cordon worker 1a. Tái tạo repo-server và application-controller sang 1b. Hai thành phần này yêu cầu tổng 896 MiB. Uncordon lại 1a và kiểm tra Argo CD. Cordon tự nó không di chuyển Pod đang chạy. Khi lặp lại nên ưu tiên eviction có kiểm tra PDB, chờ từng thành phần Ready và luôn hoàn tác cordon. Xóa trực tiếp Pod có thể gián đoạn reconcile.

```bash
kubectl -n monitoring rollout status daemonset/monitoring-alloy --timeout=180s
```

```bash
kubectl -n argocd get pods -o wide
```

```bash
kubectl get nodes
```

## Gợi ý trả lời phỏng vấn

“Em nhìn event và affinity để biết chính xác node bị thiếu chỗ rồi so requests với allocatable. Em chuyển workload linh hoạt sang node còn dung lượng để nhường chỗ cho DaemonSet. Alloy đạt 3/3 trên một control plane và hai worker. Lần sau em sẽ thử topology spread và đo lại requests trước khi đổi giới hạn.”
