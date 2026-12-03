import json
import sys
from pathlib import Path

import yaml


if len(sys.argv) != 3:
    raise SystemExit(
        "Usage: python ci/validate-dashboard.py SOURCE_JSON RENDERED_YAML"
    )

source_path = Path(sys.argv[1])
rendered_path = Path(sys.argv[2])
dashboard_key = "blogapp-overview.json"

source = json.loads(source_path.read_text(encoding="utf-8-sig"))

configmaps = []

for resource in yaml.safe_load_all(
    rendered_path.read_text(encoding="utf-8")
):
    if not isinstance(resource, dict):
        continue

    if (
        resource.get("kind") == "ConfigMap"
        and dashboard_key in resource.get("data", {})
    ):
        configmaps.append(resource)

if len(configmaps) != 1:
    raise SystemExit(
        "Expected exactly one ConfigMap containing blogapp-overview.json"
    )

embedded = json.loads(configmaps[0]["data"][dashboard_key])

if embedded != source:
    raise SystemExit("Rendered dashboard differs from exported JSON")

print("Dashboard JSON and generated ConfigMap match")