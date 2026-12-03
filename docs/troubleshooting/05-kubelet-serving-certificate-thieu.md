# 05. kubectl logs/exec lỗi TLS do kubelet chưa có serving certificate

- **Nhóm:** Kubernetes và Argo CD.
- **Trạng thái:** Đã khôi phục và triển khai auto-approver; renewal dài hạn chưa nghiệm thu.
- **Mốc tổng hợp:** 04/12/2026. Kết quả lịch sử, không phải kiểm tra live mới.

## Triệu chứng và ảnh hưởng

`kubectl exec/logs` báo `remote error: tls: internal error`; OpenSSL tới kubelet 10250 cũng nhận TLS alert. Node vẫn có thể Ready. Kubelet ghi `no serving certificate available for the kubelet`.

## Nguyên nhân và mức độ chắc chắn

Kubelet có `serverTLSBootstrap: true` nhưng chưa có chứng chỉ serving được ký. Client certificate dùng gọi API và serving certificate dùng phục vụ HTTPS là hai việc khác nhau.

## Cách debug và khắc phục đã thực hiện

1. Kiểm tra config kubelet, file `kubelet-server-current.pem`, journal và CSR có signer `kubernetes.io/kubelet-serving`.
2. Đối chiếu requester, node identity và DNS/IP SAN trước khi approve CSR phù hợp; không approve hàng loạt không kiểm tra.
3. Sau khi ký, kiểm tra lại logs/exec và metrics.
4. Đưa PostFinance kubelet-csr-approver 1.2.16 vào GitOps, giới hạn identity/DNS/IP theo thiết kế dev.

## Kết quả đã xác minh và giới hạn

CSR thủ công đạt Approved,Issued và truy cập kubelet phục hồi. Worker mới trong bài scale-out có serving CSR được controller tự approve; log controller xác nhận. Chưa thử renewal khi chứng chỉ tới hạn.

## Bài học và cách phòng ngừa

Node Ready không bảo đảm mọi endpoint kubelet dùng được. Không dùng insecure-skip-TLS-verify để che thiếu chứng chỉ.

## Gợi ý trả lời phỏng vấn

> Khi exec vào Pod bị TLS internal error, em kiểm tra tới kubelet và thấy thiếu serving certificate. Em xác minh rồi approve CSR đúng node để phục hồi, sau đó triển khai controller tự duyệt có điều kiện. Em nghiệm thu bằng một worker mới, không chỉ nhìn trạng thái controller Running.

## Lệnh chẩn đoán, khắc phục và xác minh

### Chẩn đoán và duyệt một CSR đã xác minh

SSM control plane, có k, openssl và base64. Chọn CSR thật từ danh sách; không dùng lại tên CSR lịch sử.

~~~bash
k get csr --sort-by=.metadata.creationTimestamp
read -r -p "CSR to inspect: " csr
k get csr "$csr" \
  -o jsonpath='{.spec.signerName}{"\n"}{.spec.username}{"\n"}{.spec.groups}{"\n"}{.spec.usages}{"\n"}'
k get csr "$csr" -o jsonpath='{.spec.request}' |
  base64 -d | openssl req -noout -text
k get nodes -o wide
~~~

Chỉ tiếp tục khi signer là kubernetes.io/kubelet-serving, requester/CN là đúng node, SAN DNS/IP thuộc node thực tế và usages phù hợp. Không approve chỉ dựa vào tên CSR.

~~~bash
k certificate approve "$csr" &&
k get csr "$csr"
~~~

### Xác minh phục hồi và tự động hóa

~~~bash
k -n argocd logs deployment/argocd-server --tail=20
k -n kube-system rollout status deployment/kubelet-csr-approver --timeout=180s
k -n kube-system logs deployment/kubelet-csr-approver --tail=40
k get csr --sort-by=.metadata.creationTimestamp
~~~

**Đạt:** CSR Approved,Issued; logs/metrics dùng được; ở bài thêm worker mới phải có log controller approve chính CSR mới. Không xóa chứng chỉ kubelet để ép test renewal.

## Vấn đáp sâu: hiểu luồng TLS thay vì học thuộc lệnh

**Vì sao Node Ready mà logs/exec lỗi?** Kubelet gửi heartbeat tới API bằng thông tin xác thực client. Khi lấy logs/exec, API server cần kết nối ngược tới HTTPS kubelet. Chứng chỉ serving ở đầu kubelet có thể thiếu dù đường heartbeat hoạt động.

**CSR khác certificate thế nào?** CSR là yêu cầu ký chứa public key và identity/SAN mong muốn. Approver xác minh rồi đặt approval; signer mới ký, kubelet lấy certificate để dùng. Approve không tự là bước tạo private key hay thay thế signer.

**Vì sao không tự approve tất cả?** Một yêu cầu ký sai identity/SAN có thể cấp chứng chỉ cho đối tượng không đúng. Cần ràng buộc signer, requester/node, usages và DNS/IP. Controller PostFinance trong dev không xác minh membership ASG bằng AWS API; không được kể như một bộ xác minh EC2 hoàn chỉnh.

**Đã nghiệm thu tới đâu?** Worker mới có CSR được auto-approve với log controller và metrics hoạt động; renewal khi gần hết hạn chưa được kiểm.

**Ba mốc cần nhớ:** lỗi TLS → kubelet không có serving cert → xác minh CSR và tự động hóa có giới hạn.

## Bằng chứng / nơi đối chiếu

[Runbook CSR](../kubelet-serving-csr.md).

[Quay lại danh mục](README.md)
