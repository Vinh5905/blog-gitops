import sys
from pathlib import Path

import yaml

source = Path(sys.argv[1])
destination = Path(sys.argv[2])
pods = []

for resource in yaml.safe_load_all(source.read_text(encoding="utf-8")):
    if not resource or resource.get("kind") != "Rollout":
        continue

    template = resource["spec"]["template"]

    metadata = dict(template.get("metadata", {}))
    metadata["name"] = resource["metadata"]["name"] + "-checkov"
    metadata["namespace"] = resource["metadata"].get("namespace", "default")

    pods.append({
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": metadata,
        "spec": template["spec"],
    })

if not pods:
    raise SystemExit("No Rollout Pod templates found")

destination.write_text(
    yaml.safe_dump_all(pods, sort_keys=False),
    encoding="utf-8",
)

print(f"Prepared {len(pods)} Rollout Pod templates for Checkov")