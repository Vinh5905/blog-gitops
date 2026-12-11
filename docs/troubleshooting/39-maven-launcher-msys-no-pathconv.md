# 39. Maven không tìm thấy Launcher vì biến môi trường Git Bash

- **Nhóm:** môi trường phát triển; không phải outage Kubernetes.
- **Ngày:** 11/12/2026.
- **Trạng thái:** đã tái hiện bằng biến môi trường và khôi phục Maven; full verify đạt khi dùng JDK 17 portable.

## Triệu chứng

`PYTHON=python bash scripts/verify.sh` chạy qua 44 policy tests nhưng dừng khi bắt đầu Gateway:

~~~text
Error: Could not find or load main class org.codehaus.plexus.classworlds.launcher.Launcher
Caused by: java.lang.ClassNotFoundException: org.codehaus.plexus.classworlds.launcher.Launcher
~~~

Đây là lỗi bootstrap Maven trước khi Maven chạy build project, không phải test business logic thất bại.

## Bằng chứng và nguyên nhân

Trong Maven cache có `boot/plexus-classworlds-2.8.0.jar` dung lượng 53.626 byte, chứa đúng class `org/codehaus/plexus/classworlds/launcher/Launcher.class`. Vì vậy không xóa cache ngay theo phỏng đoán download hỏng.

Trên Git Bash, `MSYS_NO_PATHCONV=1` đang có hiệu lực. Cùng Maven/JDK, chạy với biến này tái hiện Launcher error; bỏ biến thì `./mvnw -version` khởi động Maven 3.9.9 thành công. Bằng chứng khoanh vùng vào chuyển đổi đường dẫn đối số giữa Git Bash và Java Windows, không phải thiếu class trong JAR.

`MSYS_NO_PATHCONV=1 docker run ...` đặt ngay đầu **một lệnh** chỉ cấp biến cho lệnh đó; bản thân cú pháp này không làm biến tồn tại vĩnh viễn trong shell. Phiên thực tế có biến được giữ ở môi trường, nhưng chưa xác định nó xuất phát từ `export`, terminal setting hay startup file nào. Không tự quy nguyên nhân cho một dòng Docker riêng lẻ.

## Lệnh chẩn đoán và khắc phục đã dùng

Chạy trên **Git Bash**, repo source:

~~~bash
cd /d/blog_app_microservices
(
  set -eu
  printf 'MSYS_NO_PATHCONV=%s\n' "${MSYS_NO_PATHCONV-}"
  printf 'MSYS2_ARG_CONV_EXCL=%s\n' "${MSYS2_ARG_CONV_EXCL-}"
  unset MSYS_NO_PATHCONV MSYS2_ARG_CONV_EXCL
  export MAVEN_USER_HOME="$PWD/.cache/maven"
  cd api-gateway-server
  ./mvnw -version
)
~~~

Subshell giới hạn thay đổi môi trường vào bài kiểm; không sửa Java mặc định hoặc profile Git Bash. Nếu muốn tìm nguồn cấu hình biến, kiểm các dòng MSYS liên quan trong profile của mình thay vì in toàn bộ environment có thể chứa credential:

~~~bash
rg -n 'MSYS_NO_PATHCONV|MSYS2_ARG_CONV_EXCL' \
  ~/.bashrc ~/.bash_profile ~/.profile
~~~

Một vài file không tồn tại có thể khiến `rg` báo lỗi đường dẫn; chỉ đọc file thực sự có. Không xóa toàn bộ profile để chữa lỗi.

Khi Maven chạy được, output còn cho thấy Java mặc định là **26.0.2.1**, khác Java 17 của dự án. Đây là vấn đề thứ hai ở [hồ sơ 27](27-java-local-26-ci-17.md), không phải nguyên nhân thay thế cho Launcher error.

Để chạy verify bằng JDK 17 **đã tải và kiểm checksum**, nhập đường dẫn thư mục JDK có `bin/java.exe`, dùng dạng `/c/...` hoặc `/d/...` cho Git Bash:

~~~bash
cd /d/blog_app_microservices
(
  set -eu
  unset MSYS_NO_PATHCONV MSYS2_ARG_CONV_EXCL
  printf 'JDK 17 home (Git Bash path): '
  read -r jdk17_home
  test -x "$jdk17_home/bin/java.exe"
  export JAVA_HOME="$jdk17_home"
  export PATH="$JAVA_HOME/bin:$PATH"
  export MAVEN_USER_HOME="$PWD/.cache/maven"
  java -version
  (cd api-gateway-server && ./mvnw -version)
  PYTHON=python bash scripts/verify.sh
)
~~~

Kiểm version in ra đúng 17 trước khi tiếp tục; ví dụ không tự tải/chạy JDK bất kỳ. Wrapper được chạy trong working directory module.

## Kết quả và giới hạn

Đã dùng Temurin 17.0.21.1+2 portable, giữ JDK Windows mặc định 26. Verify exit 0: 44 policy tests; Gateway 5, UserAuth 12, Post 7, Comment 8 — tổng 32 Java tests và các JaCoCo gate; frontend hai tests và production build. Compose smoke signup/login/posts/comments, malformed JWT và ownership cũng PASS.

`npm ci` còn báo hai finding moderate ở thời điểm đó; không gọi full verify PASS là “zero vulnerability”. Không thay wrapper source hoặc xóa cache để đạt kết quả.

## Cách kể phỏng vấn và bài học

> Em gặp Maven Launcher ClassNotFound nhưng kiểm cache thấy class thực sự có. Em giữ nguyên JAR, chỉ thay biến môi trường Git Bash để tái hiện A/B. Bỏ MSYS_NO_PATHCONV thì Maven chạy, sau đó em chọn JDK 17 portable cho đúng project và chạy đủ verify. Em tách lỗi khởi động công cụ khỏi lỗi tương thích Java, không xóa cache hay sửa business code theo thông báo ban đầu.

**Vì sao vẫn dùng biến MSYS cho Docker?** Một số đối số Linux container cần giữ nguyên. Giới hạn biến cho riêng lệnh Docker có nhu cầu đó, thay vì export chung cho Maven/Python/CLI Windows.

**Đã sửa global terminal chưa?** Chưa có bằng chứng sửa global profile; bằng chứng đạt thuộc phiên chạy có môi trường được đặt rõ ràng.

[Danh mục buổi 11/12](BUOI-11-12-2026.md) · [Danh mục đầy đủ](README.md)
