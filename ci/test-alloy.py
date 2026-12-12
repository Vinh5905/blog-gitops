"""Render the pinned Alloy chart and validate its generated config offline."""

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import yaml

APP = Path("platform/applications/dev/platform-alloy-dev.yml")
VERSION = "1.16.0"
SHA256 = "efb95c875245af3c73a93b50331dfcece7cd573d5f788d934748a741c9c1747a"
IMAGE = "docker.io/grafana/alloy:v1.22.0"
DIGEST = "sha256:9acc2529bc1edb7f5b2bd801dd8334ebc80c158e3a9e5526ecd7c9a273d43189"


def main():
    spec = yaml.safe_load(APP.read_text())["spec"]
    source = spec["source"]
    helm = source["helm"]
    if (source["repoURL"], source["chart"], source["targetRevision"]) != (
        "https://grafana.github.io/helm-charts", "alloy", VERSION
    ):
        raise ValueError("Review the Alloy chart, checksum and validator image together")

    with tempfile.TemporaryDirectory() as tmp:
        chart = Path(tmp) / "alloy.tgz"
        url = f"https://github.com/grafana/helm-charts/releases/download/alloy-{VERSION}/alloy-{VERSION}.tgz"
        subprocess.run(["curl", "-fsSL", "--retry", "2", "-o", chart, url], check=True)
        if hashlib.sha256(chart.read_bytes()).hexdigest() != SHA256:
            raise ValueError("Unexpected Alloy chart checksum")

        args = ["helm", "template", helm["releaseName"], chart,
                "--namespace", spec["destination"]["namespace"], "-f", "-"]
        if helm.get("skipTests"):
            args.append("--skip-tests")
        rendered = subprocess.check_output(args, input=json.dumps(helm["valuesObject"]), text=True)
        docs = [doc for doc in yaml.safe_load_all(rendered) if doc]
        daemon, = [doc for doc in docs if doc["kind"] == "DaemonSet"]
        containers = daemon["spec"]["template"]["spec"]["containers"]
        if not any(c["name"] == "alloy" and c["image"] == IMAGE for c in containers):
            raise ValueError("Alloy image does not match the pinned validator")

        config, = [doc["data"]["config.alloy"] for doc in docs
                   if doc["kind"] == "ConfigMap" and "config.alloy" in doc.get("data", {})]
        path = Path(tmp) / "config.alloy"
        path.write_text(config)
        path.chmod(0o644)
        subprocess.run([
            "docker", "run", "--rm", "--network=none", "--cap-drop=ALL",
            "--mount", f"type=bind,src={path},dst=/config.alloy,readonly",
            f"{IMAGE}@{DIGEST}", "validate", "/config.alloy",
        ], check=True)


if __name__ == "__main__":
    main()
