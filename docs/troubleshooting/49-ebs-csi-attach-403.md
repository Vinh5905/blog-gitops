# 49. PVC Bound nhưng Pod kẹt ContainerCreating do EBS CSI nhận 403

**16/12/2026 · Dev · Restore Grafana từ 1b sang 1a.** Ảnh hưởng Pod kiểm chứng trong dr-lab. Grafana gốc tiếp tục chạy trên volume 1b.

## Gợi ý trả lời phỏng vấn

> Em restore một EBS từ snapshot rồi khai báo PV tĩnh. PVC Bound, Scheduler chọn đúng worker 1a nhưng Pod vẫn ContainerCreating. Event chỉ báo timeout nên em kiểm VolumeAttachment và log ebs-plugin. EC2 từ chối AttachVolume với mã 403. Em đối chiếu policy của role CSI với tag của hai volume. Volume tạo qua CLI thiếu tag quản lý. Em gắn đúng tag cho bản thử, giữ nguyên policy. CSI tự retry, Pod lên và checksum, SQLite integrity đều đạt.

## Khoanh vùng theo bằng chứng

| Bằng chứng | Kết luận và bước tiếp |
|---|---|
| PVC Bound, Pod Scheduled lên 1a | Đã binding và scheduling. Xác nhận volume cũng ở 1a |
| FailedAttachVolume, timeout external-attacher | Kiểm VolumeAttachment trước khi điều tra filesystem |
| attached=false, EBS available | Chưa attach. Trường attachError từng trống, cần đọc log controller |
| Controller 5/5, node plugin 3/3, EC2 403 UnauthorizedOperation | Tiến trình Ready vẫn có thể thiếu quyền trên một resource |
| Role blogapp-dev-ebs-csi, action ec2:AttachVolume | Đối chiếu policy thực tế, ARN resource, điều kiện tag và quyền trên instance |

### Trên control plane dev

~~~bash
k -n dr-lab describe pod grafana-dr-verify | tail -n 20
~~~

~~~bash
k get pv grafana-dr-pv -o custom-columns=EBS:.spec.csi.volumeHandle,CLAIM:.spec.claimRef.name,RECLAIM:.spec.persistentVolumeReclaimPolicy
~~~

~~~bash
k get volumeattachments -o custom-columns=PV:.spec.source.persistentVolumeName,NODE:.spec.nodeName,OK:.status.attached,ERR:.status.attachError.message | grep grafana-dr-pv
~~~

~~~bash
k -n kube-system logs -l app=ebs-csi-controller -c ebs-plugin --prefix --since=15m --tail=500 | grep -F -- "${RESTORED_VOLUME_ID:?}" | grep -E 'AttachVolume|UnauthorizedOperation' | cut -c1-600
~~~

Đặt RESTORED_VOLUME_ID từ PV trong từng terminal. Không công khai log chứa token hay thông tin định danh. Nếu không thấy log, kiểm lại nhãn controller và cửa sổ thời gian.

### Trên Git Bash với profile dev đã xác minh

~~~bash
aws iam list-attached-role-policies --role-name blogapp-dev-ebs-csi
~~~

~~~bash
aws ec2 describe-volumes --region ap-southeast-1 --volume-ids "${RESTORED_VOLUME_ID:?}" --query 'Volumes[0].[State,SnapshotId,AvailabilityZone,Tags]'
~~~

[AmazonEBSCSIDriverPolicyV2](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AmazonEBSCSIDriverPolicyV2.html) tại lần kiểm tra có nhánh ManageManagedVolumes yêu cầu `ebs.csi.aws.com/cluster=true`. Nhánh cho volume di trú kiểm tag `kubernetes.io/created-for/pvc/name`. Bản thử thiếu cả hai. Static PV chỉ tham chiếu volumeHandle. Khai báo PV không tự sao chép tag của EBS gốc.

## Cách sửa đã áp dụng

Tag quản lý còn cho phép role thực hiện các thao tác như DeleteVolume. Chỉ cấp cho volume thực sự giao CSI quản lý. Trước khi chạy, đối chiếu account, snapshot, ID volume với PV và người phụ trách. Dùng biến của lần diễn tập mới, tài nguyên cũ đã dọn.

~~~bash
(
  set -eu
  test "$(aws sts get-caller-identity --query Account --output text)" = "${EXPECTED_ACCOUNT:?}"
  v=${RESTORED_VOLUME_ID:?}
  test "$v" != "${SOURCE_VOLUME_ID:?}"
  test "$(aws ec2 describe-volumes --region ap-southeast-1 --volume-ids "$v" \
    --filters "Name=snapshot-id,Values=${SNAPSHOT_ID:?}" Name=tag:Purpose,Values=ebs-dr-drill Name=availability-zone,Values=ap-southeast-1a Name=status,Values=available \
    --query 'length(Volumes)' --output text)" = 1
  aws ec2 create-tags --region ap-southeast-1 --resources "$v" --tags Key=ebs.csi.aws.com/cluster,Value=true
)
~~~

Không mở rộng quyền toàn tài khoản, không attach thủ công. Chờ retry và kiểm lại attachment, Pod Ready, đúng volume, checksum và SQLite. Nếu vẫn 403, kiểm role thực được assume, explicit deny, permission boundary, SCP và quyền KMS khi có lỗi khóa.

**Phòng ngừa.** Gắn tag ngay khi tạo bản restore dành cho CSI. Dùng Retain cho PV thử. Nếu gắn nhầm, xác minh ownership và attachment trước khi thu hồi tag. Gỡ tag khi đang sử dụng có thể làm mất quyền detach. Sau bài lab, chờ detach rồi dọn PVC, PV và volume thử theo đúng ID.
