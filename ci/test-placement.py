"""Check placement and probes on the rendered dev Rollouts."""
import sys
from pathlib import Path

import yaml

EXPECTED = {
    "api-gateway-server": "320Mi",
    "blog-client": "64Mi",
    "commentservice": "384Mi",
    "postservice": "384Mi",
    "userauthservice": "384Mi",
}


def main():
    manifests = yaml.safe_load_all(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    seen = set()
    for doc in manifests:
        if not doc or doc.get("kind") != "Rollout":
            continue
        name = doc["metadata"]["name"]
        if name not in EXPECTED:
            continue
        seen.add(name)
        strategy = doc["spec"]["strategy"]["blueGreen"]
        assert strategy["autoPromotionEnabled"] is False, name
        assert strategy["scaleDownDelaySeconds"] == 180, name
        template = doc["spec"]["template"]
        assert template["metadata"]["labels"]["app"] == name
        pod = template["spec"]
        spread, = pod["topologySpreadConstraints"]
        assert spread["topologyKey"] == "kubernetes.io/hostname", name
        assert spread["whenUnsatisfiable"] == "ScheduleAnyway", name
        assert spread["maxSkew"] == 1, name
        selector, = spread["labelSelector"]["matchExpressions"]
        assert selector["key"] == "app" and selector["operator"] == "In", name
        assert set(selector["values"]) == set(EXPECTED), name
        anti = pod["affinity"]["podAntiAffinity"]
        assert not anti.get("requiredDuringSchedulingIgnoredDuringExecution"), name
        preference, = anti["preferredDuringSchedulingIgnoredDuringExecution"]
        term = preference["podAffinityTerm"]
        assert term["topologyKey"] == spread["topologyKey"], name
        assert term["labelSelector"]["matchLabels"] == {"app": name}, name
        container = pod["containers"][0]
        assert container["resources"]["requests"]["memory"] == EXPECTED[name], name
        assert container["readinessProbe"]["timeoutSeconds"] == 2, name
        assert container["livenessProbe"]["timeoutSeconds"] == 3, name
        assert container["livenessProbe"]["failureThreshold"] == 5, name
    assert seen == set(EXPECTED), seen
    print("PASS: dev placement, requests, probes and manual promotion")


if __name__ == "__main__":
    main()
