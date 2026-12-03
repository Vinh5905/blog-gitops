#!/bin/sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

k() {
  sudo -n /usr/bin/kubectl \
    --kubeconfig=/etc/kubernetes/admin.conf "$@"
}

k -n kube-system rollout status deployment/ebs-csi-controller \
  --timeout=300s

k -n argocd rollout status statefulset/argocd-application-controller \
  --timeout=300s

k -n argocd rollout status deployment/argocd-repo-server \
  --timeout=300s

python3 "$script_dir/bootstrap-grafana-secret.py"

run_id="$(date -u +%Y%m%dT%H%M%SZ)-$$"

sync_request=$(printf \
  '{"operation":{"info":[{"name":"bootstrap-run","value":"%s"}],"sync":{"syncOptions":["ServerSideApply=true","RespectIgnoreDifferences=true"]}}}' \
  "$run_id")

k -n argocd patch applications.argoproj.io platform-monitoring-dev \
  --type=merge \
  -p "$sync_request"

k -n argocd wait applications.argoproj.io/platform-monitoring-dev \
  --for="jsonpath={.status.operationState.operation.info[0].value}=$run_id" \
  --timeout=120s

k -n argocd wait applications.argoproj.io/platform-monitoring-dev \
  --for=jsonpath='{.status.operationState.phase}'=Succeeded \
  --timeout=600s

k -n argocd get applications.argoproj.io platform-monitoring-dev

k -n monitoring get pods -o wide

k -n monitoring get pvc