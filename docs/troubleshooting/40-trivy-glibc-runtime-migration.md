# 40. Trivy chặn glibc: vá image app xong nhưng bỏ sót image migration

- **Ưu tiên phỏng vấn:** rất cao — DevSecOps, phạm vi artifact và kiểm soát release khi pipeline chỉ hoàn thành một phần.
- **Ngày:** 11/12/2026; các version/run bên dưới là bằng chứng lịch sử.
- **Trạng thái:** đã vá bốn Java runtime và shared migration base; scan/build/release sau đó đạt. Khoảng trống migration gate trên PR vẫn là việc cần cải tiến.
- **Ảnh hưởng:** PR image gate đỏ, sau đó main đỏ ở `Publish Flyway migration images`; release GitOps mới bị chặn. Không có bằng chứng CVE đã bị khai thác trên dev.

## 1. Bối cảnh và chuỗi lỗi

Release có **tám image**: bốn Java service, một frontend và ba Flyway migration. Java Agent được đưa vào bốn app image, nhưng scanner chặn **OS package glibc**, không phải JAR Agent.

~~~text
PR: build/scan app images -> phát hiện glibc cũ
         |
         v
Vá 4 app Dockerfile -> PR app gate xanh -> merge
         |
         v
main: publish 5 app images thành công
         |
         v
build/scan migration -> cùng glibc cũ -> fail trước publish migration
         |
         v
Open dev GitOps PR bị skip -> chưa cập nhật bộ release mới vào GitOps
~~~

Đây là hai vòng sửa liên tiếp. Lần đầu review chưa bao phủ `migrations/Dockerfile`; hồ sơ ghi nhận thiếu sót phạm vi, không quy lỗi cho GitHub hay cho người copy code.

## 2. Đọc report để sửa đúng lớp

| Trường trong finding | Giá trị quan sát |
| --- | --- |
| VulnerabilityID | `CVE-2026-136270` |
| Severity | HIGH |
| PkgName | `libc-bin`, `libc6`, `locales` |
| InstalledVersion | `2.35-0ubuntu3.15` |
| FixedVersion | `2.35-0ubuntu3.19` |
| Runtime base | `eclipse-temurin:17-jre-jammy`, pin theo digest |

[Ubuntu USN-9730-1](https://ubuntu.com/security/notices/USN-9730-1), công bố 08/12/2026, liệt kê bản cập nhật glibc cho Ubuntu Jammy tương ứng. Dùng thông báo của distro đối chiếu version được backport, không so số phiên bản upstream đơn thuần.

Trong Dockerfile đã có `apt-get ... --only-upgrade`, nhưng danh sách chọn package chỉ gồm nhóm apt/brotli/OpenSSL. `apt-get update` làm mới chỉ mục; nó **không tự nâng mọi package đã cài**. Vì thiếu glibc trong danh sách nên ba package vẫn ở bản cũ.

Pin base digest giúp xác định base đã dùng, không biến nội dung base thành an toàn vĩnh viễn. CVE/database scanner có thể được cập nhật sau ngày image được phát hành. Cũng không kết luận Agent gây CVE chỉ vì finding xuất hiện trong PR thêm Agent.

## 3. Các mốc bằng chứng

| Mốc | Kết quả quan sát | Giới hạn |
| --- | --- | --- |
| [PR CI 48713651391](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48713651391) | Bốn Java image mỗi image có ba finding glibc nói trên; frontend không có các finding này | Không phải mọi image đều có cùng vấn đề |
| [PR CI 48715439009](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48715439009) | Năm app image qua gate sau khi vá bốn Dockerfile | Không scan đủ ba migration image ở PR này |
| [Main 48716399277](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48716399277) | Publish app thành công; migration scan fail ở UserAuth; publish/sign migration và GitOps PR skip | Vòng `set -e` dừng ở image đầu, không khẳng định hai migration còn lại đã được scan trong run lỗi |
| Kiểm local bản vá migration | Cả ba target build, Flyway CLI chạy và scan qua cùng policy | Là local evidence, phải tiếp tục kiểm main release |
| [Main 48719974760](https://github.com/Vinh5905/blog_app_microservices/actions/runs/48719974760) | App/migration build, scan và publication/signing hoàn thành | Không thay việc kiểm deploy/request trên cluster |
| [GitOps PR #24](https://github.com/Vinh5905/blog-gitops/pull/24) | Tám digest khớp artifact release; merge `d41dd970f981e7a910c2b00e3c492b9b1f3f08ec` | Migration/deployment sau merge vẫn cần nghiệm thu riêng |

Source [PR #18](https://github.com/Vinh5905/blog_app_microservices/pull/18) merge `92bf9e855b01f9c3813d57d39866830d7910141f`; [PR #19](https://github.com/Vinh5905/blog_app_microservices/pull/19) vá migration, merge `8594d626cb42aca56ea7d5a6f04e528e0fa86bdf`.

## 4. Cách khoanh vùng khi CI đỏ

Trên **Git Bash local**, có `gh` đã đăng nhập. Đọc đúng run đã fail và artifact, không chỉ nhìn trạng thái branch mới nhất:

~~~bash
cd /d/blog_app_microservices
printf 'Run ID cần kiểm tra: '
read -r run_id
gh run view "$run_id" --repo Vinh5905/blog_app_microservices
gh run view "$run_id" --repo Vinh5905/blog_app_microservices --log-failed
gh api "repos/Vinh5905/blog_app_microservices/actions/runs/$run_id/artifacts" \
  --jq '.artifacts[] | [.name, .id, .expired] | @tsv'
~~~

Phân biệt build fail, scanner finding, scanner không cập nhật DB, publish permission và registry network. Ở ca này có JSON report chỉ ra package/fixed version nên sửa package inventory; không xử lý như lỗi scanner hạ tầng.

Sau khi download đúng artifact Trivy vào thư mục riêng, ví dụ dùng stdlib đọc report (thay path đầu vào). Lệnh chỉ in inventory finding, không sửa report:

~~~bash
python - report.trivy.json <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
for result in report.get("Results", []):
    for item in result.get("Vulnerabilities") or []:
        if item.get("Severity") in {"HIGH", "CRITICAL"}:
            print(result.get("Target"), item.get("PkgName"),
                  item.get("VulnerabilityID"), item.get("InstalledVersion"),
                  "->", item.get("FixedVersion") or "no fix listed")
PY
~~~

Đọc cả `.Results[].Packages` khi cần xác minh phiên bản package trong report. Image tag hoặc tên module không đủ: đối chiếu source commit, build target và digest trong release artifact.

## 5. Bản sửa thực tế

Giữ security gate. Thêm `libc-bin libc6 locales` vào danh sách nâng package trong:

- `api-gateway-server/Dockerfile`
- `userauthservice/Dockerfile`
- `postservice/Dockerfile`
- `commentservice/Dockerfile`
- `migrations/Dockerfile`, stage `flyway-base` dùng chung ba target.

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends --only-upgrade \
        apt libapt-pkg6.0 libbrotli1 libssl3 openssl \
        libc-bin libc6 locales \
    && rm -rf /var/lib/apt/lists/*
~~~

Đây là đoạn sửa của bản đã debug, không phải chỉ thị downgrade image hiện tại về base lịch sử. Nếu dùng base mới, đối chiếu inventory và advisory mới trước.

Nâng package qua apt lấy bản có sẵn trong repository ở lúc build, do đó **cùng Dockerfile/base digest chưa bảo đảm cùng output digest qua mọi thời điểm**. Build xong lấy digest mới, scan/sign rồi cập nhật GitOps. Muốn tái lập chặt hơn cần quản lý cả apt snapshot/package versions; đó chưa phải thay đổi đã triển khai ở đây.

Non-root, checksum dependency, Flyway clean disabled và digest pin được giữ. Không xóa dependency khỏi báo cáo, không ignore CVE, không giảm severity gate hoặc dùng `continue-on-error` để lấy CI xanh.

## 6. Kiểm lại cả ba migration target

Chạy trên Git Bash ở repo source với Docker/Trivy hoạt động và version/config scanner khớp pipeline. Đây là **runbook tái kiểm**, không được chạy trong lần biên tập docs. Trong lần sửa thật đã dùng Trivy 0.74.0; kiểm cả OS và Java library theo policy. `--ignore-unfixed` nghĩa là bỏ qua finding chưa có bản vá, không phải tuyên bố không có lỗ hổng nào.

~~~bash
cd /d/blog_app_microservices
(
  set -eu
  for service in userauthservice postservice commentservice; do
    image="blogapp-local/migration-$service:review"
    docker build --file migrations/Dockerfile \
      --target "$service" --tag "$image" .
    docker run --rm --network none "$image" -v
    trivy image --scanners vuln --severity HIGH,CRITICAL \
      --ignore-unfixed --exit-code 1 "$image"
  done
)
~~~

Không thay lệnh scan đầy đủ bằng chỉ `trivy --pkg-types os` rồi kết luận cả image an toàn. CLI Flyway chạy chứng minh entrypoint/dependencies khởi động được, chưa chứng minh kết nối RDS/migrate schema thành công. UID migration vẫn 10001 và cần kiểm riêng theo image configuration/runtime.

Kết quả đã ghi nhận: cả ba target build và CLI khởi động; full scan theo policy không còn finding chặn, glibc ở `2.35-0ubuntu3.19`. Main release tiếp theo đạt; artifact verified-release `16490457928` và migration evidence `16490043621` được đối chiếu với tám digest trong GitOps PR #24.

## 7. Vì sao app đã publish mà chưa được deploy?

Registry chứa artifact đã build, còn GitOps repo chứa desired state cho cluster. Publish app thành công không tự đổi `release-values.yaml`. Job mở GitOps PR phụ thuộc đủ bằng chứng release nên khi migration job thất bại, nó bị skip.

Kết quả là registry có thể có năm app image mới nhưng **bộ release này chưa được đưa vào GitOps bằng run lỗi đó**. Đây là điều đã quan sát trong pipeline, không phải giao dịch atomic trên registry: không có rollback tự xóa năm image vừa publish. Việc giữ digest cũ trong GitOps ngăn cluster nhận một bộ release chưa đủ evidence qua luồng này.

## 8. Phòng ngừa: đã có gì, còn thiếu gì?

| Đã làm | Chưa làm / đề xuất tiếp |
| --- | --- |
| Vá đủ bốn app Dockerfile và shared migration base | Bổ sung build/scan migration trước merge PR |
| Local kiểm đủ ba target migration trước merge sửa lỗi | Tránh đợi main mới phát hiện regression ở target ít chạy |
| Main scan trước publish migration, release PR phụ thuộc job | Tối ưu thứ tự để phát hiện đủ bộ trước khi publish từng nhóm |
| Release pin digest và đối chiếu tám image với artifact | Theo dõi CVE định kỳ vì kết quả scan có thể thay đổi theo DB |

Tại mốc này `publish-migrations` vẫn chỉ chạy khi `push` lên `main` và phụ thuộc `publish-images`. Không kể “em đã thêm PR migration gate” vì chưa có thay đổi đó. Việc phát hiện khoảng trống này là bài học, không được ghi thành tính năng đã hoàn thành.

## 9. Cách kể phỏng vấn trong 90 giây

> Khi thêm Java Agent, CI chặn bốn Java image vì glibc của Ubuntu Jammy có bản vá mới. Em đọc Trivy JSON, thấy đúng ba package đang ở 3.15 và fixed version là 3.19, nên sửa apt upgrade thay vì bỏ scan hay đổ lỗi cho Agent. PR xanh sau khi vá bốn app Dockerfile, nhưng sau merge job Flyway vẫn đỏ. Em truy build graph và nhận ra migration dùng chung một runtime base riêng, lại chỉ được scan trên main nên bị bỏ sót khi review phạm vi. Em vá shared stage, build và scan cả ba target, kiểm CLI và non-root rồi chờ main release đạt. Em đối chiếu đủ tám digest trước GitOps PR. Run thất bại đã publish app image nhưng không mở release PR vì migration chưa qua gate. Bài học là inventory mọi artifact, phân biệt registry với desired state, và cần thêm migration gate trước merge; phần gate mới này em chưa triển khai.

## 10. Câu hỏi đào sâu

### Bài tập xử lý release dở dang

**Tình huống:** bốn app Java đã publish, frontend cũng có image, nhưng một migration bị chặn. Có nên cập nhật tag app trong GitOps ngay?

**Quyết định trong ca này:** giữ nguyên release đang phục vụ. Trước khi đề xuất deploy một phần, phải chứng minh phiên bản app mới tương thích schema hiện tại và xác định migration nào thực sự cần. Trong sự cố này chưa có căn cứ tách release.

| Câu hỏi | Bằng chứng phải lấy | Sai lầm dễ mắc |
|---|---|---|
| PR đã scan đúng thứ bị lỗi chưa? | Đối chiếu matrix, target Dockerfile và tên image trong log PR với job main | Đếm số job xanh mà bỏ qua target |
| Thư viện nào bị chặn? | Đọc loại package, installed version, fixed version và distro của từng image | Thấy commit thêm Java Agent rồi quy lỗi cho JAR |
| Vá một Dockerfile đủ chưa? | Vẽ quan hệ base → stage cuối → từng runtime và migration | Kiểm tra stage build trong khi gói cũ vẫn ở final stage |
| Bản được deploy có đúng bản đã scan? | Ghép commit, image digest đã scan, digest publish và revision GitOps | Tag trùng tên chưa đủ để nhận diện nội dung |

**Lệnh đối chiếu khi tái diễn** trong repo ứng dụng, với GitHub CLI đã đăng nhập. Chọn run PR và main của cùng thay đổi, ghi lại SHA vì squash merge có thể đổi SHA.

~~~bash
gh run list --limit 15 --json databaseId,event,headSha,conclusion,workflowName
# Đặt PR_RUN và MAIN_RUN theo hai ID vừa xem.
for run in "${PR_RUN:?}" "${MAIN_RUN:?}"; do
  gh run view "$run" --json jobs --jq '.jobs[] | [.name,.conclusion] | @tsv'
done
gh run view "$MAIN_RUN" --log-failed | grep -Ei 'glibc|flyway|trivy|migration' | tail -40
~~~

**Nếu chạy lại cùng commit mà scanner đổi kết quả?** So digest và phiên bản cơ sở dữ liệu lỗ hổng trước. Một lần quét lại xanh chưa chứng minh bản vá đã vào image. Đây là cách kiểm tra bổ sung khi tái diễn, không khẳng định mọi digest lịch sử đều đã lưu.

**Ba package cùng CVE là ba lỗ hổng độc lập à?** Không nhất thiết. Một CVE có thể được report trên nhiều binary package từ cùng source glibc; phải đọc package và advisory thay vì chỉ đếm dòng.

**Pin digest rồi vì sao còn CVE?** Digest cố định nội dung, không cố định tri thức về lỗ hổng hay security support theo thời gian.

**Scanner xanh bảo đảm không có CVE?** Không. Chỉ nói đúng scope, version database và policy ở thời điểm scan. Ở đây là không còn finding chặn theo gate, có `ignore-unfixed`.

**Vì sao không sửa pom.xml?** Finding thuộc OS package, không phải Maven dependency. Chọn đúng lớp tránh thay ứng dụng không cần thiết.

**Vì sao scan một migration không đủ?** Shared base giúp suy luận chung, nhưng mỗi target còn có SQL/cấu hình/content khác. Gate phải kiểm cả artifact thực tế; run fail đầu tiên cũng chưa chạy đủ vòng loop.

**Build -v thành công đủ nghiệm thu migration chưa?** Chưa. Cần migration Job kết nối TLS đúng database và thành công trên cluster; đó là bước sau với [truststore](41-rds-truststore-init-restart-alias.md).

**PR xanh nhưng main đỏ có phải GitHub lỗi không?** Không trong ca này. Hai event chạy tập job khác nhau; migration chỉ nằm ở luồng main.

**Em xử lý bằng cách nào để không bỏ gate?** Nâng đúng package được advisory chỉ ra, giữ fail-on-policy, scan lại đủ target và dùng evidence/digest xác định release.

Ca Flyway cũ về user/runtime/JDBC nằm riêng ở [hồ sơ 20](20-flyway-image-security-gate.md); không gộp hai lần lỗi thành một nguyên nhân.

[Danh mục buổi 11/12](BUOI-11-12-2026.md) · [Ôn phỏng vấn](PHONG-VAN.md) · [Danh mục đầy đủ](README.md)
