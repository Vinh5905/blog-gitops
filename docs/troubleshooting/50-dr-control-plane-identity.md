# 50. Đổi IP control plane khi restore etcd

## Bối cảnh và rủi ro

Máy cũ `10.10.10.106` đã tắt. Bản recovery vẫn trỏ tới IP và FQDN cũ trong manifest etcd, probe API, kubelet.conf, scheduler.conf và controller-manager.conf. Máy mới là `10.10.10.143`. Đây là sai lệch phát hiện trước khi khởi động. Không có bằng chứng một lỗi x509 đã thực sự xảy ra.

## Cách phân biệt

- `connection refused` gợi ý kiểm tra tiến trình, địa chỉ listen và port trước.
- `certificate is valid for ...` gợi ý SAN không bao phủ tên hoặc IP client sử dụng. CA đúng vẫn có thể gặp lỗi này.
- Node đăng ký sai tên cần kiểm tra hostname và CN của kubelet. Thay IP trong YAML không cấp lại danh tính đã ký.
- API sẵn sàng nhưng đọc Secret thất bại cần đối chiếu encryption provider và khóa của snapshot. CA và khóa giải mã Secret có vai trò khác nhau.

Trên SSM máy thay thế, chỉ in thông tin công khai.

```bash
hostname -f
```

```bash
sudo openssl x509 -in /etc/kubernetes/pki/apiserver.crt -noout -ext subjectAltName
```

```bash
sudo grep -E -- '--name=|--initial-cluster=|--listen-peer-urls=|--advertise-client-urls=' /etc/kubernetes/manifests/etcd.yaml
```

```bash
sudo grep -H 'server:' /etc/kubernetes/*.conf
```

## Cách xử lý và nghiệm thu

Giữ CA và khóa ký, cấp lại certificate server và peer cho đúng địa chỉ, dựng kubeconfig kubelet theo FQDN mới. Chỉnh probe, peer URL và endpoint nội bộ đồng bộ. Giữ endpoint NLB ổn định trong admin.conf. Restore vào data directory mới rồi kiểm tra trực tiếp trước khi đổi target.

```bash
sudo kubectl --kubeconfig=/etc/kubernetes/admin.conf --server=https://10.10.10.143:6443 get --raw='/readyz?verbose'
```

BEFORE còn và AFTER mất chứng minh điểm rollback. Revision tăng từ 96886 lên trên một tỷ sau bump. Truy vấn Exact tại 97478 trả Expired sau mark-compacted. Controller phải lấy lại danh sách thay vì chờ revision cũ. Cả bốn static Pod đạt 1/1.

## Gợi ý trả lời phỏng vấn

“Em tách ba bài toán là khôi phục dữ liệu, duy trì danh tính và thay địa chỉ. Em kiểm tra SAN và peer trước khi bật controller, dùng hai ConfigMap để kiểm chứng mốc thời gian và thử đọc Secret. Sau đó em mới chuyển NLB. Cụm vẫn có một control plane nên bài này chứng minh khả năng phục hồi, chưa chứng minh HA.”
