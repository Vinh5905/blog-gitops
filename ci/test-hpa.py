"""Check the dev Gateway HPA and Argo CD settings without accessing a cluster."""

import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
GATEWAY = "api-gateway-server"
HPA = "HorizontalPodAutoscaler"
NS = "blogapp-dev"


def render(mode="app", *options, reject=None):
    overlay = "ci/config-values.yaml" if mode == "config" else "environments/dev/release-values.yaml"
    result = subprocess.run(
        ["helm", "template", "blogapp", "charts/blogapp", "-n", NS,
         "-f", "environments/dev/values.yaml", "-f", overlay,
         "--set", f"chartMode={mode}", *options],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    if reject:
        if result.returncode == 0 or reject not in result.stderr:
            raise ValueError(f"Expected rejection for {options}: {result.stderr}")
        return
    if result.returncode:
        raise RuntimeError(result.stderr)
    return [doc for doc in yaml.safe_load_all(result.stdout) if doc]


def spec(path):
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))["spec"]


def main():
    app = render()
    hpa, = [d for d in app if d["kind"] == HPA]
    assert hpa["apiVersion"] == "autoscaling/v2"
    assert hpa["metadata"]["namespace"] == NS and hpa["metadata"]["name"] == GATEWAY
    rules = hpa["spec"]
    assert rules["scaleTargetRef"] == {
        "apiVersion": "argoproj.io/v1alpha1", "kind": "Rollout", "name": GATEWAY,
    }
    assert (rules["minReplicas"], rules["maxReplicas"]) == (1, 2)
    assert rules["metrics"] == [{"type": "Resource", "resource": {
        "name": "cpu", "target": {"type": "Utilization", "averageUtilization": 60},
    }}]
    assert rules["behavior"]["scaleUp"]["stabilizationWindowSeconds"] == 0
    assert rules["behavior"]["scaleDown"]["stabilizationWindowSeconds"] == 180

    gateway, = [d for d in app if d["kind"] == "Rollout" and d["metadata"]["name"] == GATEWAY]
    bg = gateway["spec"]["strategy"]["blueGreen"]
    assert bg["autoPromotionEnabled"] is False and bg["scaleDownDelaySeconds"] == 180
    assert bg["prePromotionAnalysis"]["templates"][0]["templateName"] == "blogapp-revision-metrics"
    assert bg["previewReplicaCount"] == 1
    for container in gateway["spec"]["template"]["spec"]["containers"]:
        assert container["resources"]["requests"]["cpu"] == "100m"
    assert not any(d["kind"] == HPA for d in render("config"))
    # Only the Gateway preview count and HPA resource may change.
    bg["previewReplicaCount"] = 2
    assert render("app", "--set", "gatewayHpa.previewReplicaCount=2") == app
    del bg["previewReplicaCount"]
    disabled = render("app", "--set", "gatewayHpa.enabled=false")
    assert disabled == [d for d in app if d["kind"] != HPA], "HPA flag changed other resources"

    project = spec("projects/blogapp-dev.yml")
    assert {"group": "autoscaling", "kind": HPA} in project["namespaceResourceWhitelist"]
    argo = spec("environments/dev/app-application.yaml")
    assert "RespectIgnoreDifferences=true" in argo["syncPolicy"]["syncOptions"]
    exceptions = [x for x in argo["ignoreDifferences"] if "/spec/replicas" in x.get("jsonPointers", [])]
    assert exceptions == [{"group": "argoproj.io", "kind": "Rollout", "name": GATEWAY,
                           "namespace": NS, "jsonPointers": ["/spec/replicas"]}]
    invalid = [
        ("minReplicas", "0"), ("maxReplicas", "0"), ("targetCPU", "0"),
        ("maxReplicas", "1.5"), ("enabled", "yes"), ("minReplicas", "3"),
        ("previewReplicaCount", "0"), ("previewReplicaCount", "1.5"),
    ]
    for key, value in invalid:
        render("app", "--set", f"gatewayHpa.{key}={value}", reject=key)
    print(f"PASS: Gateway HPA, Blue-Green, Argo CD, disabled/config modes and {len(invalid)} invalid inputs")


if __name__ == "__main__":
    main()
