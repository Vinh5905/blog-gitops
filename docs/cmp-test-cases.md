# Kiểm thử Helm + SOPS CMP trên dev

**Phạm vi.** Đây là fixture kiểm tra CMP ban đầu. Dev hiện dùng cấu hình riêng và ba migration Job. Không đưa dữ liệu smoke cũ trở lại môi trường đang chạy. Khi thử khôi phục, cần xác nhận giải mã được cấu hình của đúng revision trên đích tách biệt và tránh in Secret ra log.

Các bài dưới đây dùng giá trị mẫu `blogapp-test` và commit smoke test `00568eb785cd1fb91016053ce7dd39be7f35826a`. Renderer chạy SOPS để giải mã `environments/dev/secrets.enc.yaml`, rồi dùng Helm để render Secret `blogapp-cmp-smoke` ở `chartMode=config`.

| Bài kiểm thử | Nơi chạy | Kết quả ghi nhận |
| --- | --- | --- |
| SOPS mã hóa rồi giải mã trong sidecar | Cluster dev | Đạt, `CMP SOPS decrypt OK` |
| Helm render Secret mẫu | Windows Git Bash | Đạt, `DEMO_VALUE` khớp giá trị mẫu |
| Argo CD sync Secret từ Git | Cluster dev | Đạt, `Synced`, `Healthy`, `Succeeded` và `DEMO_VALUE` khớp |
| Thiếu age private key | Docker cục bộ | Đạt, `rc=128`, `stdout=[]` |
| Ciphertext bị sửa | Docker cục bộ | Đạt, `message authentication failed`, `rc=25`, `stdout=[]` |
| Chart lỗi cú pháp | Docker cục bộ | Đạt, `unclosed action`, `rc=1`, `stdout=[]` |
| `source.path` không tồn tại | Cluster dev | Đạt, `ComparisonError` với `app path does not exist`, sync `Unknown` |

## 1. SOPS mã hóa rồi giải mã trong sidecar

Chạy trong **phiên SSM trên automation host**, tại repo `blog-infra` với `.venv` đã kích hoạt. Hàm `dev_kubectl` dùng Ansible để chạy `kubectl` trên control plane. Dùng lại hàm này ở mục 3 và 7.

```bash
dev_kubectl() {
  ansible role_control_plane -i ansible/inventories/dev/aws_ec2.yml --become -m ansible.builtin.command -a "/usr/bin/kubectl --kubeconfig=/etc/kubernetes/admin.conf $1"
}

cmp_script=$(cat <<'SH'
umask 077
work_dir=$(mktemp -d)
trap "rm -f \"$work_dir/sample.yaml\" \"$work_dir/sample.enc.yaml\"; rmdir \"$work_dir\"" EXIT
sample="demo: blogapp-test"
recipient=age1gld2rz09vwj8svf2j5sss6gms6dv2mk6efzjqkz7svv0weaprv5q5h3p9f
printf "%s\n" "$sample" > "$work_dir/sample.yaml"
sops encrypt --age "$recipient" --input-type yaml --output-type yaml "$work_dir/sample.yaml" > "$work_dir/sample.enc.yaml"
decrypted=$(sops decrypt --input-type yaml --output-type yaml "$work_dir/sample.enc.yaml")
test "$decrypted" = "$sample"
printf "CMP SOPS decrypt OK\n"
SH
)
dev_kubectl "-n argocd exec deployment/argocd-repo-server -c blogapp-helm-sops -- /bin/sh -ec '$cmp_script'"
```

`CMP SOPS decrypt OK` xác nhận sidecar đọc được private key đã mount và giải mã được mẫu. SOPS nhận đường dẫn file YAML để xác định đầu vào. Nếu đọc qua stdin, cần thêm `--filename-override`.

## 2. Helm render Secret mẫu

Chạy trong **Git Bash trên Windows**, tại `D:\blog-gitops`.

```bash
helm template blogapp charts/blogapp --namespace blogapp-dev --set chartMode=config --set-string secrets.cmpSmokeTest=blogapp-test
```

Kết quả mong đợi là Secret `blogapp-cmp-smoke` trong namespace `blogapp-dev`, có `data.DEMO_VALUE` bằng `YmxvZ2FwcC10ZXN0` (base64 của `blogapp-test`). Giá trị đến từ `.Values.secrets.cmpSmokeTest`, được truyền bằng `--set-string` cho bài Helm này. Trong CMP, giá trị đến từ file SOPS đã giải mã.

## 3. Argo CD sync Secret từ Git

Trong **phiên SSM trên automation host**, dùng các lệnh sau để tái hiện lần đăng ký và sync ban đầu trên dev khi Application `blogapp-dev-config` chưa được tạo.

```bash
revision=00568eb785cd1fb91016053ce7dd39be7f35826a
gitops_raw="https://raw.githubusercontent.com/Vinh5905/blog-gitops/$revision"
dev_kubectl "apply -f $gitops_raw/environments/dev/config-application.yaml"
dev_kubectl '-n argocd describe applications.argoproj.io blogapp-dev-config'
```

Khi Argo CD đã liệt kê Secret cần tạo, yêu cầu sync đúng commit vừa kiểm tra. Với Application đã sync, có thể chạy thẳng hai lệnh kiểm tra bên dưới.

```bash
dev_kubectl "-n argocd patch applications.argoproj.io blogapp-dev-config --type=merge -p '{\"operation\":{\"sync\":{\"revision\":\"$revision\"}}}'"
```

```bash
dev_kubectl '-n argocd get applications.argoproj.io blogapp-dev-config -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status,OPERATION:.status.operationState.phase,REVISION:.status.operationState.syncResult.revision'
dev_kubectl "-n blogapp-dev get secret blogapp-cmp-smoke -o jsonpath='{.data.DEMO_VALUE}'"
```

Trước khi sync, Argo CD đã báo `Source Type: Plugin`, `OutOfSync`, `Missing` và liệt kê Secret cần tạo. Sau khi sync commit smoke test, Application báo `Synced`, `Healthy`, `Succeeded` và Secret trả về `YmxvZ2FwcC10ZXN0`. Bài này xác nhận toàn bộ luồng **Git → SOPS → Helm → Argo CD → Kubernetes Secret**. Chỉ truy vấn `DEMO_VALUE` của Secret mẫu.

## Chuẩn bị cho các bài Docker

Chạy trong **Git Bash trên Windows**, tại `D:\blog-gitops`, với Docker Desktop đang chạy và image `blogapp-argocd-cmp:dev` đã build từ `D:\blog-infra\ansible\files\argocd-cmp`. Image dùng repo ở chế độ chỉ đọc và chạy ngoại tuyến. Mỗi bài tự tạo container tạm bằng `--rm`.

```bash
age_key="$(cygpath -m "$LOCALAPPDATA")/BlogApp/secrets/blogapp-dev.agekey"

run_cmp_container() {
  MSYS_NO_PATHCONV=1 docker run --rm --pull=never --network none \
    --mount "type=bind,source=$(pwd -W),target=/repo,readonly" \
    --workdir /repo/environments/dev "$@"
}

run_cmp_with_key() {
  run_cmp_container \
    --mount "type=bind,source=$age_key,target=/run/test-age-key,readonly" \
    -e SOPS_AGE_KEY_FILE=/run/test-age-key \
    --entrypoint /bin/sh blogapp-argocd-cmp:dev -ec "$1"
}
```

## 4. Thiếu age private key

```bash
output=$(run_cmp_container --entrypoint /usr/local/bin/render-blogapp blogapp-argocd-cmp:dev)
rc=$?
printf 'rc=%s\nstdout=[%s]\n' "$rc" "$output"
```

SOPS phải báo thiếu age identity hoặc không lấy được data key. Bài đạt khi renderer trả mã khác `0` và `stdout=[]`. Lần chạy đã ghi nhận `rc=128`.

## 5. Ciphertext bị sửa

Chạy file gốc trước để xác nhận key hoạt động. Sau đó sửa riêng phần `data` của `cmpSmokeTest` trong bản sao tạm bên trong container.

```bash
run_cmp_with_key '
  render-blogapp >/dev/null
  printf "File goc: render OK\n"

  fixture=$(mktemp -d)
  mkdir -p "$fixture/environments/dev"
  cp -R /repo/charts "$fixture/charts"
  cp values.yaml "$fixture/environments/dev/values.yaml"
  sed -E "s/(cmpSmokeTest: ENC\[AES256_GCM,data:)[^,]+/\1AAAAAAAAAAAAAAAA/" \
    secrets.enc.yaml > "$fixture/environments/dev/secrets.enc.yaml"

  cd "$fixture/environments/dev"
  if output=$(render-blogapp); then
    printf "FAIL: renderer chap nhan ciphertext da sua\n"
    exit 1
  else
    rc=$?
    printf "rc=%s\nstdout=[%s]\n" "$rc" "$output"
    test -z "$output"
  fi
'
```

Bài đạt khi thấy `File goc: render OK`, sau đó SOPS báo `cipher: message authentication failed`, mã thoát khác `0` và `stdout=[]`. Lần chạy đã ghi nhận `rc=25`.

## 6. Chart lỗi cú pháp

Dùng file mã hóa gốc và key đúng. Tạo `broken-test.yaml` với template `{{` chưa đóng trong bản sao chart bên trong container.

```bash
run_cmp_with_key '
  fixture=$(mktemp -d)
  mkdir -p "$fixture/environments"
  cp -R /repo/environments/dev "$fixture/environments/"
  cp -R /repo/charts "$fixture/"
  printf "%s\n" "{{" > "$fixture/charts/blogapp/templates/broken-test.yaml"

  cd "$fixture/environments/dev"
  if output=$(render-blogapp); then
    printf "FAIL: renderer chap nhan chart loi\n"
    exit 1
  else
    rc=$?
    printf "rc=%s\nstdout=[%s]\n" "$rc" "$output"
    test -z "$output"
  fi
'
```

Bài đạt khi Helm báo `unclosed action` tại `broken-test.yaml`, mã thoát khác `0` và `stdout=[]`. Lần chạy đã ghi nhận `rc=1`.

## 7. `source.path` không tồn tại

Trong **phiên SSM trên automation host**, tạo một Application tạm, trỏ vào commit smoke test và thư mục `environments/dev-does-not-exist`. Argo CD tự so sánh khi thấy Application mới. Chỉ cần quan sát kết quả reconcile.

```bash
ansible role_control_plane -i ansible/inventories/dev/aws_ec2.yml --become -m ansible.builtin.command -a '{
  "cmd": "/usr/bin/kubectl --kubeconfig=/etc/kubernetes/admin.conf create -f -",
  "stdin": "{\"apiVersion\":\"argoproj.io/v1alpha1\",\"kind\":\"Application\",\"metadata\":{\"name\":\"blogapp-dev-bad-path-test\",\"namespace\":\"argocd\"},\"spec\":{\"project\":\"blogapp-dev\",\"source\":{\"repoURL\":\"https://github.com/Vinh5905/blog-gitops.git\",\"targetRevision\":\"00568eb785cd1fb91016053ce7dd39be7f35826a\",\"path\":\"environments/dev-does-not-exist\",\"plugin\":{\"name\":\"blogapp-helm-sops-v1\"}},\"destination\":{\"server\":\"https://kubernetes.default.svc\",\"namespace\":\"blogapp-dev\"}}}"
}'

dev_kubectl '-n argocd describe applications.argoproj.io blogapp-dev-bad-path-test'
```

Nếu Application đã tồn tại, chạy lệnh `describe` để xem kết quả. Lần chạy trên dev ngày 13/11/2026 ghi nhận `ComparisonError` với `environments/dev-does-not-exist: app path does not exist` và sync `Unknown`. Health vẫn là `Healthy` vì Application thử chưa có tài nguyên con để đánh giá. Dựa vào `Status → Conditions` và trạng thái sync để xác nhận bài này. Sau khi ghi nhận kết quả, xóa Application tạm.

```bash
dev_kubectl '-n argocd delete applications.argoproj.io blogapp-dev-bad-path-test --ignore-not-found'
```

Bản sao ciphertext bị sửa và template lỗi nằm trong container tạm. Application thử đường dẫn chỉ tồn tại trên cluster. Commit file hướng dẫn này để lưu cách chạy lại các bài.

## CI cho `blog-gitops`

Nên có một workflow GitHub Actions chạy trên PR vào `main`. CI kiểm tra cấu hình trước khi merge. Argo CD đọc Git và sync cấu hình vào dev.

1. Kiểm cú pháp YAML, cấu trúc `Application`/`AppProject` và sự tồn tại của `spec.source.path` đối với nguồn Git trong chính repo. Với nguồn Helm, kiểm tên chart và version được pin.
2. Chạy `helm lint` và `helm template` cho `chartMode=app` và `chartMode=config`. Dùng dữ liệu mẫu cho config mode, kiểm Secret mẫu chỉ xuất hiện ở config mode và xác thực schema Kubernetes cùng schema CRD tương ứng khi có.
3. Khi tự động hóa các bài renderer, sinh cặp age key tạm trong job và mã hóa fixture riêng. Dùng fixture đó để chạy ca thành công, thiếu key, ciphertext bị sửa và chart lỗi. Age private key dev chỉ dùng cho luồng dev.

Giữ các bài kiểm thử cần cluster như sync Secret và lỗi `source.path` trong runbook dev. Khi workflow PR chạy ổn định, dùng required status check trên `main` để chặn merge khi CI thất bại. [GitHub Docs về protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
