# Controlled drill: PostService metrics unavailable

Status: completed. Real-rule FIRING, restored scrape/inactive state, policy removal and Slack RESOLVED confirmed.

## Goal and baseline

Exercise the existing BlogAppMetricsUnavailable rule through Prometheus, Alertmanager and Slack, then restore scraping and observe RESOLVED. This is a real scrape-failure test; it does not prove a business API outage detector. The 29 offline promtool scenarios and Slack delivery test remain separate evidence.

Operator baseline: no Kubernetes NetworkPolicy in blogapp-dev, PostService revision779b785f69 Running/Ready at172.20.36.169 on worker1a, Prometheus172.20.36.159 without hostNetwork. Supplementary read-only discovery found policy API projectcalico.org/v3; global Calico policies, namespaced Calico policies and ClusterNetworkPolicies were empty. Systemd255 is available. Server dry-run accepted the exact test NetworkPolicy; no policy/timer/fault was created by these checks.

## Scope and cleanup

The temporary ingress policy selects only app=postservice and revision779b785f69. TCP8080 remains allowed; ingress9090 from ordinary Pod networking is excluded. Egress is unchanged. Kubelet traffic from the resident node is allowed by Kubernetes NetworkPolicy semantics; the monitoring loop also checks the Pod remains Ready. HTTP200/401/403 only verifies an API response, not a full authenticated CRUD smoke test.

Before policy creation, a root transient systemd timer is armed to request deletion after8minutes. It survives terminal disconnect while the control-plane host/systemd/API remain available. Script errors or interruption also attempt immediate cleanup; a failed deletion leaves the timer armed. The script normally stops after observing up0 and FIRING, leaving the independent timer active while the operator confirms Slack. The resource is temporary; do not add it to Kustomize/GitOps desired state.

If no FIRING appears within5minutes, the script exits and restores scraping. Do not call the drill successful if up remains1. Check dataplane enforcement/long-lived connection behavior and target labels before retrying, rather than weakening the rule.

## Run on the control plane

Keep Grafana tunnels running in their own terminals. Use the other control-plane session with the existing k function.

```bash
(
  set -eu

  policy=blogapp-postservice-metrics-drill
  unit=blogapp-postservice-metrics-cleanup

  test -z "$(k -n blogapp-dev get networkpolicies.networking.k8s.io -o name)"
  test "$(k -n blogapp-dev get rollout postservice \
    -o jsonpath='{.status.phase}')" = "Healthy"
  test "$(k -n blogapp-dev get rollout postservice \
    -o jsonpath='{.status.blueGreen.activeSelector}')" = "779b785f69"

  cleanup() {
    if k -n blogapp-dev delete networkpolicies.networking.k8s.io "$policy" \
      --ignore-not-found --timeout=20s
    then
      sudo systemctl stop "$unit.timer" >/dev/null 2>&1 || true
    fi
  }

  trap cleanup EXIT
  trap 'exit 130' HUP INT TERM

  sudo systemd-run \
    --unit="$unit" \
    --on-active=8m \
    --timer-property=AccuracySec=1s \
    --collect \
    /usr/bin/kubectl \
    --kubeconfig=/etc/kubernetes/admin.conf \
    --request-timeout=30s \
    -n blogapp-dev delete networkpolicies.networking.k8s.io "$policy" \
    --ignore-not-found --wait=false

  sudo systemctl is-active --quiet "$unit.timer"

  k create -f - <<'YAML'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: blogapp-postservice-metrics-drill
  namespace: blogapp-dev
  labels:
    app.kubernetes.io/managed-by: manual-alert-drill
spec:
  podSelector:
    matchLabels:
      app: postservice
      rollouts-pod-template-hash: "779b785f69"
  policyTypes:
    - Ingress
  ingress:
    - ports:
        - protocol: TCP
          port: 8080
YAML

  prom_ip=$(k -n monitoring get service monitoring-kube-prometheus-prometheus \
    -o jsonpath='{.spec.clusterIP}')

  python3 - "$prom_ip" <<'PY'
import json
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

base = "http://" + sys.argv[1] + ":9090"

def query(expression):
    url = base + "/api/v1/query?" + urllib.parse.urlencode({"query": expression})
    with urllib.request.urlopen(url, timeout=10) as response:
        data = json.load(response)
    assert data["status"] == "success", data.get("error")
    return data["data"]["result"]

deadline = time.monotonic() + 300

while time.monotonic() < deadline:
    raw = subprocess.check_output([
        "sudo", "/usr/bin/kubectl",
        "--kubeconfig=/etc/kubernetes/admin.conf",
        "--request-timeout=10s", "-n", "blogapp-dev",
        "get", "pods", "-l",
        "app=postservice,rollouts-pod-template-hash=779b785f69",
        "-o", "json",
    ], text=True)
    pods = json.loads(raw)["items"]
    assert len(pods) == 1, "STOP: unexpected PostService Pod count"
    assert any(
        item["type"] == "Ready" and item["status"] == "True"
        for item in pods[0]["status"].get("conditions", [])
    ), "STOP: PostService is not Ready; restoring scrape"

    try:
        with urllib.request.urlopen(
            "https://dev.blogapp.todicode.tech/api/post/getAllPosts",
            timeout=10,
        ) as response:
            api_status = response.status
    except urllib.error.HTTPError as error:
        api_status = error.code
    assert api_status in (200, 401, 403), f"STOP: API HTTP {api_status}"

    targets = query(
        'up{namespace="blogapp-dev",endpoint="management",job="postservice"}'
    )
    alerts = query(
        'ALERTS{alertname="BlogAppMetricsUnavailable",'
        'namespace="blogapp-dev",job="postservice"}'
    )
    states = {item["metric"]["alertstate"] for item in alerts}
    state = "firing" if "firing" in states else (
        "pending" if "pending" in states else "inactive"
    )
    values = [item["value"][1] for item in targets]

    print(
        f'up={values} | alert={state} | Pod=Ready | API_HTTP={api_status}',
        flush=True,
    )

    if state == "firing" and any(float(value) == 0 for value in values):
        print("PASS: real rule FIRING after scrape failure", flush=True)
        break

    time.sleep(10)
else:
    raise SystemExit("STOP: no FIRING within 5 minutes; restoring scrape")
PY

  trap - EXIT HUP INT TERM
  printf 'Check Slack for [FIRING] BlogAppMetricsUnavailable / postservice.\n'
  printf 'The independent timer will remove the policy after 8 minutes.\n'
)

```

## Immediate manual restoration

After FIRING is confirmed, or whenever stopping the test:

```bash
k -n blogapp-dev delete networkpolicies.networking.k8s.io \
  blogapp-postservice-metrics-drill --ignore-not-found
sudo systemctl stop blogapp-postservice-metrics-cleanup.timer
```

If the timer has already expired/unloaded, inspect the policy and scrape state; an unloaded timer is not evidence the delete failed or succeeded.

Confirm up returns1, the custom rule becomes inactive and Alertmanager resolves the same alert labels. Slack RESOLVED may wait for the configured group_interval5m. Verify no test policy remains, PostService remains Ready and application HTTPS is healthy. Record timestamps and user confirmation of both notifications. Do not record live acceptance from the dry-run alone.

## Prepared validation

Local Bash/Python syntax and exact selector/allowed-port structure passed; timer-active check precedes create. Server dry-run accepted the policy. Additional API discovery was needed because this cluster exposes Calico under projectcalico.org/v3 rather than the older crd.projectcalico.org path.

References: https://kubernetes.io/docs/concepts/services-networking/network-policies/ ; https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html


## Live evidence: FIRING confirmed

Operator ran the documented drill and reported PASS: real rule FIRING after scrape failure. The provided Slack screenshot shows [FIRING] BlogAppMetricsUnavailable, summary Metrics unavailable for postservice, Environment dev and Namespace blogapp-dev. The message describes scrape/no-target failure for at least two minutes. This confirms live detection and notification for the existing availability rule, beyond the previous synthetic Alertmanager delivery test. It does not establish an API outage or live validation of the HTTP5xx/p95 rules.

The independent cleanup timer was armed by the drill. The next step is manual restoration or verification after timer expiry: policy absent, PostService scrape up1, no active availability alert for postservice, Pod still Ready, then operator confirmation of Slack RESOLVED. Do not mark the drill fully closed based on FIRING alone.


## Live evidence: restoration and RESOLVED confirmed

Operator reported PASS: scrape restored; PostService availability alert inactive. The same PostService Pod779b785f69-f6xzs remained1/1Running with0restarts, age106minutes; namespace policy listing returned No resources found. The provided Slack screenshot confirms [RESOLVED] BlogAppMetricsUnavailable / postservice / environmentdev / namespaceblogapp-dev. Slack UI showed FIRING4:27 and RESOLVED4:32; this is UI notification timing, not a measured five-minute application outage or a clock-synchronized recovery SLA.

The availability-rule drill is closed: actual scrape failure→PrometheusFIRING→Alertmanager/SlackFIRING→scrape restoration and inactive rule→SlackRESOLVED. The Pod did not restart and no test NetworkPolicy remains. This does not prove live behavior of the HTTP5xx or latency rules, which have offline promtool coverage. No application image, worker count, Secret or persistent volume was changed for this drill.
