# 42. Grafana từ chối login: phân biệt Secret, database và khóa đăng nhập tạm thời

- **Ưu tiên:** tra cứu vận hành; không cần học trước ba ca trọng tâm.
- **Ngày:** 11/12/2026.
- **Trạng thái:** đã reset admin từ Secret vào đúng database, nhận diện khóa tạm thời; sau đó đăng nhập và xem trace trên Grafana được.
- **Phạm vi:** Grafana 13.3.2, database SQLite trên PVC của dev. Không mặc định áp dụng cùng đường dẫn/cách reset cho Grafana dùng external database hoặc SSO.

## Triệu chứng và bằng chứng

Màn hình báo `Login failed — Invalid username or password` khi dùng `admin`. Dù đã lấy password từ Secret, UI vẫn từ chối. Sau lệnh đồng bộ password, log server vẫn có:

~~~text
too many consecutive incorrect login attempts for user - login for user temporarily blocked
~~~

Log request `/login` trả 401, lần cuối quan sát là `2026-12-11T03:34:38Z`, tức **10:34:38 giờ Việt Nam**. Đây là bằng chứng trực tiếp về khóa tạm thời; thông báo UI chung không mô tả hết nguyên nhân.

## Ba lớp cần hiểu

| Lớp | Vai trò | Kiểm gì? |
| --- | --- | --- |
| Kubernetes Secret `monitoring-grafana-admin` | Cấp admin-user/admin-password cho bootstrap | Secret có đúng tên/key/user không, không in password vào log |
| Database Grafana trên PVC | Lưu tài khoản và password hash thực tế | CLI có đang dùng đúng config/data path và đúng admin ID không |
| Authentication/rate protection | Có thể chặn login sau nhiều lần sai | Log server, thời điểm lần thử gần nhất, cửa sổ khóa cấu hình |

Admin password bootstrap không phải cơ chế bắt database cũ luôn khớp Secret sau mọi thay đổi. Pod restart cũng không tạo database mới vì PVC còn đó. Ngược lại, khóa tạm thời có thể tiếp tục ảnh hưởng dù password vừa reset đúng. Ca này **không đủ bằng chứng kết luận chắc password database ban đầu khác Secret**; điều được xác nhận là reset đã chạy thành công và server có chặn đăng nhập tạm thời.

## Chẩn đoán trước khi reset

Chạy trên **SSM control plane**, không paste password vào câu lệnh, screenshot hoặc chat:

~~~bash
k -n monitoring get pods -l app.kubernetes.io/name=grafana -o wide
k -n monitoring get pvc monitoring-grafana
k -n monitoring logs deployment/monitoring-grafana -c grafana \
  --since=15m --tail=150
k -n monitoring get deployment monitoring-grafana \
  -o jsonpath='{range .spec.template.spec.containers[?(@.name=="grafana")].env[*]}{.name}{" secret="}{.valueFrom.secretKeyRef.name}{" key="}{.valueFrom.secretKeyRef.key}{"\n"}{end}'
~~~

Output cuối chỉ hiện tên biến và tham chiếu Secret, không hiện giá trị. Đọc log nội bộ để tìm password-auth/blocked, không chia sẻ nguyên log nếu có dữ liệu nhạy cảm. Nếu service/pod/port-forward trỏ nhầm instance thì phải sửa đích trước; không reset nhiều Grafana theo phỏng đoán.

## Reset có kiểm soát bằng CLI, giữ password ngoài argv

Chỉ dùng khi đã xác nhận **đúng dev, Secret là nguồn password mong muốn, tài khoản bootstrap `admin` với ID 1 vẫn là đối tượng cần reset**, và có quyền quản trị. Nếu admin đã đổi tên/ID hoặc dùng external auth/database, xác định lại trước. Chuẩn bị backup theo quy trình của môi trường; không xóa SQLite/PVC để “reset sạch”.

Trong lần xử lý thực tế, password được đọc từ Secret vào bộ nhớ Python rồi gửi qua stdin của CLI. Runbook dưới đây thể hiện cùng cách làm, không thay đổi Secret và không in password:

~~~bash
python3 - <<'PY'
import base64
import json
import subprocess

kubectl = ["sudo", "/usr/bin/kubectl",
           "--kubeconfig=/etc/kubernetes/admin.conf",
           "--request-timeout=60s", "-n", "monitoring"]
result = subprocess.run(
    kubectl + ["get", "secret", "monitoring-grafana-admin", "-o", "json"],
    capture_output=True, check=True,
)
data = json.loads(result.stdout)["data"]
username = base64.b64decode(data["admin-user"], validate=True).decode("utf-8")
password = base64.b64decode(data["admin-password"], validate=True)
if username != "admin":
    raise SystemExit("Stop: verify actual admin identity and ID before reset")
if not password or b"\n" in password or b"\r" in password:
    raise SystemExit("Stop: password must be non-empty and single-line for this CLI")
command = kubectl + [
    "exec", "-i", "deployment/monitoring-grafana", "-c", "grafana", "--",
    "grafana", "cli", "--homepath", "/usr/share/grafana",
    "--config", "/etc/grafana/grafana.ini",
    "--configOverrides", "cfg:default.paths.data=/var/lib/grafana",
    "admin", "reset-admin-password", "--user-id", "1", "--password-from-stdin",
]
reset = subprocess.run(command, input=password + b"\n", capture_output=True)
if reset.returncode:
    raise SystemExit("Reset failed; inspect configuration/database/CLI separately")
print("PASS: Đã đồng bộ mật khẩu admin từ Secret vào database Grafana")
PY
~~~

Không bật shell tracing hoặc in `data`/`password`. CLI đọc password từ stdin để tránh shell history/process argv; điều này không có nghĩa người có quyền đọc Secret trên cluster mất quyền truy cập nó.

`--homepath`, `--config`, data path phải khớp instance đang phục vụ. Reset nhầm một SQLite khác có thể báo thành công nhưng không thay tài khoản của Grafana đang mở. [Tài liệu Grafana CLI](https://grafana.com/docs/grafana/latest/administration/cli/) mô tả lựa chọn admin ID, password stdin và config; đối chiếu CLI đúng version khi nâng chart.

## Khi reset PASS nhưng login vẫn bị chặn

1. Đọc log để xác nhận còn khóa tạm thời, không reset lặp hoặc thử password liên tục.
2. Dừng retry, kiểm thời điểm hiện tại và cửa sổ khóa theo cấu hình/version; trong phiên này đã hướng dẫn đợi khoảng sáu phút tính từ lần thử cuối quan sát.
3. Mở cửa sổ riêng tư, bỏ credential trình duyệt tự điền cũ và thử đúng tài khoản/password một lần sau cửa sổ khóa.
4. Kiểm log của chính lần thử đó. Nếu còn lỗi thì tiếp tục xác minh instance/database/identity, không mặc định chờ vô hạn.

Không tắt brute-force protection, không public password, không xóa PVC hoặc cài lại stack. Chờ khóa hết chỉ xử lý lớp authentication; không thay việc xác nhận credential đúng.

## Kết quả và bài học phỏng vấn

Người vận hành về sau mở được Grafana Explore/Tempo và thấy trace `blogapp-trace-smoke`, rồi trace request thật. Đây là bằng chứng truy cập đã phục hồi; không suy ra reset password đã tự xóa mọi session/token hay mọi yếu tố khác đều được kiểm.

> Em tách lỗi đăng nhập thành desired Secret, password hash trong database bền vững và cơ chế khóa tạm thời. Sau reset bằng CLI vào đúng data path, log vẫn nói login tạm bị chặn do nhiều lần sai. Em dừng retry, giữ cơ chế bảo vệ, chờ cửa sổ khóa rồi thử lại; không xóa PVC. Điểm quan trọng là đọc log xác thực thay vì chỉ nhìn thông báo UI chung, và không truyền password bằng argv.

**Vì sao Secret đúng mà login chưa chắc đúng?** Secret là một nguồn cấu hình; database đã tồn tại có trạng thái riêng, và authentication còn có các điều kiện bảo vệ khác.

**Đã chứng minh Secret/DB lệch từ đầu chưa?** Chưa. Không lưu được bằng chứng so sánh password hash trước reset; chỉ xác minh được quá trình reset và log khóa tạm thời.

[Danh mục buổi 11/12](BUOI-11-12-2026.md) · [Danh mục đầy đủ](README.md)
