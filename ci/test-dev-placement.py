"""Check rendered dev placement without kubectl, AWS credentials or a live cluster."""
import json
from pathlib import Path
import subprocess

import yaml

BASE = Path(__file__).resolve().parents[1] / "platform/applications/dev"
ZONE = "topology.kubernetes.io/zone"
TARGETS = {
    "ingress": "traefik",
    "storage": "ebs-csi-controller",
    "rollouts": "argo-rollouts",
    "metrics": "metrics-server",
    "monitoring": "monitoring-kube-prometheus-operator",
    "loki": "loki",
}


def application(name):
    path = BASE / f"platform-{name}-dev.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))["spec"]


def render(name, target):
    app = application(name)
    src = app["source"]
    helm = src["helm"]
    release = helm.get("releaseName", f"platform-{name}-dev")
    cmd = [
        "helm", "template", release, src["chart"], "--repo", src["repoURL"],
        "--version", src["targetRevision"], "--namespace", app["destination"]["namespace"],
        "--kube-version", "1.36.6", "-f", "-",
    ]
    result = subprocess.check_output(cmd, input=json.dumps(helm["valuesObject"]).encode())
    kind = "StatefulSet" if name == "loki" else "Deployment"
    resource, = (doc for doc in yaml.safe_load_all(result)
                 if doc and doc["kind"] == kind and doc["metadata"]["name"] == target)
    return resource["spec"]


def check(name, workload):
    pod = workload["template"]
    spec = pod["spec"]
    if name == "loki":
        annotations = pod["metadata"]["annotations"]
        assert annotations["cluster-autoscaler.kubernetes.io/safe-to-evict-local-volumes"] == "temp"
        assert "cluster-autoscaler.kubernetes.io/safe-to-evict" not in annotations
        assert {v["name"] for v in spec["volumes"] if "emptyDir" in v} == {"temp"}
        mounts = {m["name"]: m["mountPath"] for c in spec["containers"] for m in c["volumeMounts"]}
        assert mounts["temp"] == "/tmp" and mounts["storage"] == "/var/loki"
        assert any(v["metadata"]["name"] == "storage" for v in workload["volumeClaimTemplates"])
    elif name in ("monitoring", "metrics"):
        affinity = spec["affinity"]["nodeAffinity"]
        terms = affinity["preferredDuringSchedulingIgnoredDuringExecution"]
        assert any({"key": ZONE, "operator": "In", "values": ["ap-southeast-1b"]}
                   in t["preference"]["matchExpressions"] for t in terms)
        assert "requiredDuringSchedulingIgnoredDuringExecution" not in affinity
    else:
        assert workload["replicas"] >= 2
        rule, = (r for r in spec["topologySpreadConstraints"] if r["topologyKey"] == ZONE)
        assert rule["maxSkew"] == 1
        if name in ("ingress", "rollouts"):
            assert rule["whenUnsatisfiable"] == "DoNotSchedule"
            assert rule["matchLabelKeys"] == ["pod-template-hash"]
            assert rule["nodeTaintsPolicy"] == "Honor"
            assert rule.get("minDomains", 1) == 1
        else:
            assert rule["whenUnsatisfiable"] == "ScheduleAnyway"
        labels = rule["labelSelector"]["matchLabels"]
        assert labels and labels.items() <= pod["metadata"]["labels"].items()


if __name__ == "__main__":
    args = application("cluster-autoscaler")["source"]["helm"]["valuesObject"]["extraArgs"]
    assert args["skip-nodes-with-local-storage"] == "true"
    for name, target in TARGETS.items():
        check(name, render(name, target))
        print(f"PASS {target}", flush=True)
