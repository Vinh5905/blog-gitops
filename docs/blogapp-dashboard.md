# BlogApp dev dashboard

**2026-12-12.** The six-panel Overview and the [Gateway HPA dashboard](../platform/manifests/dev/monitoring/blogapp-gateway-hpa.json) are separate exports. Use the [HPA acceptance notes](gateway-hpa-bluegreen.md) to interpret active and preview replicas during promotion.

Dashboard `BlogApp / Dev Overview` was created in Grafana and exported as Classic JSON. Its UID is `advfcrz`; preserve this UID when updating the same dashboard.

## Files and ownership

- `platform/manifests/dev/monitoring/blogapp-overview.json`: six panels, PromQL, layout, units and 30-second refresh. Uses the existing Prometheus datasource UID `prometheus`.
- `platform/manifests/dev/monitoring/kustomization.yaml`: generates ConfigMap `blogapp-grafana-dashboard` in namespace `monitoring`, with label `grafana_dashboard: "1"`. The name hash is disabled so updates replace the same ConfigMap.
- `platform/applications/dev/platform-monitoring-config-dev.yml`: Argo CD Application managing this Kustomize directory. The root Application discovers it after merge.
- `projects/monitoring-dev.yml`: allows this Application to read the GitOps repository as well as the monitoring chart repository.
- `ci/validate-dashboard.py`: verifies that the generated ConfigMap contains the same dashboard JSON as the export.

Flow: Git JSON → Kustomize ConfigMap → Argo CD sync → existing Grafana dashboard sidecar → provisioned dashboard.

## Panels

| Panel | Meaning | Unit |
| --- | --- | --- |
| Service availability | Prometheus scrape status of the four Java services | UP / DOWN |
| JVM heap used | Total heap used by all Pods of each application | IEC bytes |
| Process CPU | Average process CPU usage across each application's Pods | Percent |
| HTTP request rate | Requests per second, excluding Actuator endpoints | req/s |
| HTTP 5xx error rate | Server-error requests divided by all requests | Percent |
| HTTP latency p95 | Histogram estimate of the 95th percentile request duration | ms |

The CPU metric is different from HPA CPU utilization relative to resource requests. Active and preview Pods are both included. HTTP panels may have no data when services are idle; no-traffic error ratios and p95 are not interpreted as successful requests.

## Validation and deployment

Local review passed JSON parsing, Kustomize rendering, ConfigMap namespace/name/label checks and the real validator. A temporary modified dashboard was rejected. The workflow renders monitoring before uploading manifests, then validates embedded JSON after installing Checkov/PyYAML and before scanning manifests.

Before merging the dashboard PR, apply the reviewed commit's `projects/monitoring-dev.yml` to the cluster. This AppProject is bootstrapped separately. After merge, verify `platform-root-dev` and `platform-monitoring-config-dev` are Synced/Healthy, the ConfigMap exists in `monitoring`, and Grafana displays UID `advfcrz` with all six panels. Deployment verified on 2026-12-03 after PR #14 merged: the operator confirmed both Applications Synced/Healthy and the ConfigMap present. Read-only SSM command 1a875803-045d-4c79-8a20-febc264e4b05 confirmed Argo tracking ownership, UID advfcrz, six panels and matching ConfigMap/sidecar file SHA-256 aaa85cbc31e60860ba588b45c6c214d795d5305e6d8990b7001686a63290b6bd. Grafana logged successful provisioning and the sidecar reload returned HTTP 200. The checksum also matches the exported JSON blob in reviewed commit d17c8bc0bc39bd05b0f89e034db49bf8de3ac063.

Git is the source of truth after provisioning. UI edits do not automatically update this repository; export and review subsequent changes through a PR. Never place Grafana passwords, API tokens or datasource credentials in dashboard JSON.
