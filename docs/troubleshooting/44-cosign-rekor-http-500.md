# CI ký image thất bại: Rekor HTTP 500 và GitHub OIDC JSON

Cập nhật 12/12/2026, giờ Việt Nam. Đã xác minh lỗi và điều kiện retry; chưa có release thành công cho source request logging tại mốc ghi nhận này. Không coi các bản config/pool đã nghiệm thu là image request logger mới.

## Bối cảnh và ảnh hưởng

Source PR #20 thêm ApiRequestLoggingFilter đã merge tại bbb17666abfab940483f5adcbbbbf7b74aa13ebe. Backend CI run 48757499484 đã qua các test, Sonar, Trivy và Gitleaks, nhưng job Publish verified images thất bại ở bước ký image. Publish Flyway migration images và Open dev GitOps PR bị skipped do phụ thuộc vào job publish.

Hai attempt của run này đều thất bại khi gọi Rekor. Lỗi ở job attempt 2:

```text
signing bundle: Post https://rekor.sigstore.dev/api/v1/log/entries
status 500: unexpected result from transparency log
```

Image gateway digest daef59f0e82811692610cc89ac0048c8aab356f2acf8941cf6a95c2c6e8b0dbd đã được push trước khi signing thất bại. Một digest tồn tại trên registry chưa chứng minh đủ năm image đã ký/verify hoặc toàn bộ release đã hoàn thành; không đưa digest push dở này vào GitOps để bỏ qua pipeline.

## Cách phân biệt lớp lỗi

- Test/scan PASS chỉ xác nhận các gate tương ứng; publication/signing còn là bước riêng.
- Lỗi được trả từ HTTP request tới Rekor, không phải bằng chứng Java compile/test lỗi hoặc Kubernetes không kéo được image.
- HTTP 500 chưa cho biết nguyên nhân bên trong Sigstore. Không có đủ bằng chứng để khẳng định outage toàn cầu, phiên bản Cosign không tương thích hoặc GitHub gặp lỗi.
- Workflow pin Cosign binary v3.1.3 qua cosign-installer action v4.1.2. Hai version này có vai trò khác nhau; không đọc version installer thành version binary.
- Bài hardening/evolution của Sigstore không yêu cầu người dùng Cosign thông thường đổi endpoint để xử lý lỗi này. Không dùng lỗi 500 làm lý do tắt transparency-log upload hoặc bỏ verify.

## Điều kiện retry đã kiểm ngày 12/12

1. Main source vẫn đúng bbb17666abfab940483f5adcbbbbf7b74aa13ebe; không lấy run cũ để phát hành một HEAD khác.
2. Backend CI run 48757499484 vẫn ở attempt 2/failure, job lỗi là publish/signing; chưa có GitOps release PR mới.
3. Artifact release-images-48757499484-1 chưa expired, hết hạn 09:54:27 UTC ngày 12/12, tương ứng 16:54:27 giờ Việt Nam. Các artifact scan cũng còn hạn tại lần kiểm tra. Hết hạn thì cần build/gate mới, không giả lập hoặc bỏ gate để retry publish.
4. Run 48843556101 màu xanh là Trivy published image rescan, event schedule, chỉ có job rescan. Nó không publish source mới và không giải quyết signing của Backend CI.

## Thao tác hướng dẫn cho người vận hành

Mở đúng [Backend CI run 48757499484](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48757499484), chọn Re-run jobs -> Re-run failed jobs -> Re-run jobs. GitHub giữ SHA/ref của run gốc và chạy lại cả các job phụ thuộc; các job không chạy lại giữ outputs cũ. Không cần sửa code chỉ để tạo trigger khi nguyên nhân đang là lỗi dịch vụ tạm thời và artifact còn hợp lệ.

Theo dõi lần lượt Publish verified images, Publish Flyway migration images và Open dev GitOps PR. Chỉ review GitOps PR sau khi có release evidence hoàn chỉnh, đối chiếu source SHA, digest, chữ ký/verify, scan policy và image migration. Sau merge vẫn phải kiểm green, smoke và promote có kiểm soát.

Nếu retry tiếp tục cùng HTTP 500, lưu run attempt/job/log mới và kiểm service/client với bằng chứng; tránh lặp vô hạn hoặc hạ các gate bảo mật. Đó là trạng thái trước attempt 3; kết quả kiểm tra tiếp theo được ghi riêng bên dưới.

## Gợi ý trả lời phỏng vấn

CI có nhiều lớp độc lập: test xanh chưa đồng nghĩa image đã phát hành. Em tìm đúng job và bước thất bại, đọc lỗi HTTP từ dịch vụ ký, kiểm SHA và artifact còn hợp lệ rồi retry có giới hạn. Em giữ bước ký/verify, không lấy image push dở làm release. Khi thấy một workflow khác xanh, em kiểm tên/event/jobs để tránh nhầm rescan với publish. Chỉ bổ sung kết quả recovery sau khi có bằng chứng thực tế.

Tham khảo: [GitHub rerun workflows/jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs), [Sigstore Rekor evolution](https://blog.sigstore.dev/rekor-evolution/), [Sigstore public instance hardening](https://blog.sigstore.dev/rekor-public-instance-hardening/).


## Attempt 3: lỗi mới khi lấy token OIDC

Backend CI run 48757499484, attempt 3, job Publish verified images 150213462466 đã đi qua điểm lỗi Rekor cũ. Tại 2026-12-11T18:44:11Z (01:44:11 ngày 12/12 giờ Việt Nam), Cosign attest --type slsaprovenance1 cho UserAuth thất bại:

```text
retrieving ID token: reading ID token: fetching ambient OIDC credentials:
invalid character 'u' looking for beginning of value
```

Đây là lỗi đọc JSON ở bước lấy token OIDC để ký provenance, trước khi attestation đó hoàn tất. Không suy diễn ký tự u là một thông báo unauthorized, không khẳng định outage GitHub toàn cầu hoặc code logger sai vì log không có HTTP status/body tương ứng. Job migration 150214547726 và Open dev GitOps PR 150214547159 tiếp tục bị skip. Các image/attestation đã push một phần không phải completed release.

Cosign v3.1.3 có retry transport errors trong GitHub OIDC provider, nhưng khi decoder JSON trả lỗi thì provider trả lỗi ngay. Đối chiếu [mã nguồn đúng version](https://github.com/sigstore/cosign/blob/v3.1.3/pkg/providers/github/github.go). Workflow đã có id-token: write; chưa có bằng chứng cần đổi quyền hoặc đổi version.

### Bản sửa đã chuẩn bị, chưa áp dụng vào source

Đề xuất scripts/cosign_retry.py bọc các lời gọi Cosign của publisher app và migration: tối đa ba lần, đợi 5 rồi 15 giây, timeout 180 giây/lần. Chỉ retry các mẫu OIDC JSON lỗi đã quan sát, HTTP 429/500/502/503/504 và một số lỗi mạng tạm thời. Lỗi chữ ký, identity, issuer, quyền truy cập và lỗi không nhận diện dừng ngay. Retry timeout có giới hạn; không bảo đảm dịch vụ bên ngoài sẽ hồi phục. Lời gọi ký lặp lại có thể để lại thêm bằng chứng ký trên registry/log nếu lần trước đã được dịch vụ xử lý nhưng client chưa nhận kết quả.

Giữ nguyên identity, issuer, source SHA, sign/attest/verify và điều kiện tạo release-manifest.json sau khi đủ năm app đạt. Không dùng continue-on-error hoặc tắt tlog. Migration dùng cùng helper để tránh lặp lỗi ở job sau. Token vẫn được Cosign lấy lại ở mỗi process; helper không lưu/in token hay biến môi trường.

Đã thử trên bản sao tạm của tracked scripts/security/workflow: 51 Python policy tests PASS (44 cũ + 7 test retry); bash -n của migration publish step PASS. So sánh nguyên văn xác nhận workflow chỉ thêm hàm wrapper trong migration publish step và publisher chỉ thay dispatcher Cosign. Các test bao gồm retry thành công, hết retry vẫn lỗi, timeout, lỗi trust/auth không retry và stdout thất bại không được nhận là verification thành công. Đây là kiểm thử local với mock, chưa chứng minh OIDC/signing thật trên GitHub hoặc recovery của release. Source thật chưa bị chỉnh trong batch chuẩn bị này.

Sau khi người vận hành copy code: chạy full scripts/verify.sh với JDK17, diff check, commit/push và review PR. Sau merge phải theo dõi run mới trên main; rerun run cũ vẫn dùng workflow/code của SHA cũ và không nhận helper mới. Chỉ tiếp tục GitOps/deploy sau khi app/migration publication và các evidence đều đạt.


### Đã triển khai bản sửa trên source PR #21

Theo yêu cầu người vận hành, đã áp dụng helper vào repo source, commit f61c859da3641c5733ea66abae8a8d56a913d819 trên fix/cosign-transient-retry và mở [draft PR #21](https://github.com/Vinh5905/blog_app_microservices/pull/21). Thêm test CLI cho migration: tổng 52 policy tests, gồm tám test helper/CLI. Full scripts/verify.sh trên JDK17 PASS: 44 Java tests không skip, các coverage gate, hai frontend tests và production build. Lần đầu full verify dừng vì Docker Desktop chưa chạy; sau khi khởi động Docker, chạy lại toàn bộ thành công. Không bỏ qua integration tests. npm vẫn báo hai moderate findings đã có trước; không thay dependency/scan policy.

Workflow YAML và migration bash -n PASS, đối chiếu cấu trúc xác nhận chỉ thêm wrapper trong step migration. Source working tree sạch sau push. CI tự trigger theo pull_request tại đúng SHA, [run 48856355635](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48856355635); tại mốc ghi nhận đang chạy, Classify CI inputs và Gitleaks đã success. Chưa ghi nhận PR CI hoàn tất, merge, main publication hoặc GitOps release mới. Các đoạn đề xuất/chưa áp dụng phía trên mô tả trạng thái lịch sử trước batch này.


### Release recovery được xác minh sau merge PR #21

PR #21 đã merge tại e947c8ba3ec8ae5508267edada5f180780bbe8e5. [Main Backend CI 48857934698](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48857934698), attempt1, completed/success: đủ 18 jobs đạt, bao gồm app publication, migration publication và Open dev GitOps PR. Đọc artifact verified-release-48857934698-1 (16562648598) xác nhận completed release-manifest đúng source SHA, năm image có signature/SBOM/provenance verified=true và đủ 15 verification JSON không rỗng. Artifact migration-evidence-48857934698-1 (16561193378) chứa đúng ba migration image, signature evidence không rỗng; các report đính kèm không có HIGH/CRITICAL có FixedVersion.

Đã review [GitOps PR #31](https://github.com/Vinh5905/blog-gitops/pull/31) tại head3cf5a44f5e40c3a1b9fdcf1bb71e3b57d1bbd1d7: chỉ environments/dev/release-values.yaml thay đổi, tám image reference khớp chính xác app/migration manifests, source SHA trùng release, Helm render gate PASS, mergeable=true. Chưa merge GitOps ở mốc kiểm tra; chưa khẳng định dev đã dùng request logger mới.

Log app job150244078911 và migration job150246999141 không có marker transient failure; retry của helper. Vì vậy có bằng chứng publication/recovery thành công với code mới, nhưng không có bằng chứng retry đã được kích hoạt hoặc chính retry làm dịch vụ hồi phục. Bounded-retry behavior được xác minh bằng unit/CLI tests; nguyên nhân bên trong dịch vụ gây hai kiểu lỗi trước vẫn chưa được xác định. Đây là ranh giới cần nêu rõ khi vấn đáp.

Bước tiếp theo: người vận hành merge GitOps PR31, kiểm migration và green mới, smoke preview và log/trace correlation rồi mới promote; kiểm HTTPS sau promote. Không dùng việc main CI xanh thay cho nghiệm thu cluster.


### Nghiệm thu release trên dev hoàn tất

GitOps PR31 đã merge/sync011df05. Người vận hành smoke backend preview/gateway preview PASS rồi promote đủ năm Rollout; blue cũ scale0 theo delay180s và full HTTPS smoke PASS. SSM f05bda0d-9eb1-45d9-be3f-089c5b2f605c xác minh gateway với cả UserAuth/Post/Comment dùng cùng Trace ID trong Tempo và Loki. Sau scale-in hai worker, full HTTPS smoke3334eb45-1b74-48f4-b041-3d7fa6428a23 và kiểm cuối dd1aedf0-9db0-40b7-8f1d-163471417b27 đều Success: App Synced/Healthy, năm Rollout/mỗi một replica, năm PVC giữ nguyên và bốn app scrape targetup1. Như vậy logger release đã được phát hành và nghiệm thu ở tải nhẹ, không còn trạng thái chờ GitOps của các mốc trước. Không suy ra retry đã được kích hoạt trong main run xanh, không khẳng định nguyên nhân nội bộ Rekor/GitHub hoặc mọi vấn đề hạ tầng đã giải quyết.
