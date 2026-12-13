#!/usr/bin/env python3
"""Create the Tunnel Secret once from a hidden prompt on the dev control plane."""

import getpass
import json
from pathlib import Path
import subprocess
import sys
import warnings


def kubectl(*args, input_text=None):
    result = subprocess.run(
        ["kubectl", "--kubeconfig=/etc/kubernetes/admin.conf",
         "--request-timeout=20s", *args],
        input=input_text, text=True, capture_output=True,
    )
    if result.returncode:
        # Do not repeat API errors that may contain submitted Secret data.
        raise SystemExit("kubectl failed; check node identity, namespace and permissions.")
    return result.stdout.strip()


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run directly in an interactive SSM terminal as root.")
    if not Path("/etc/kubernetes/manifests/kube-apiserver.yaml").is_file():
        raise SystemExit("Expected the kubeadm control plane.")
    namespace, name = "cloudflare-tunnel", "cloudflared-token"
    nodes = json.loads(kubectl("get", "nodes", "-o", "json"))
    control_planes = [n for n in nodes["items"] if
                      "node-role.kubernetes.io/control-plane" in n["metadata"].get("labels", {})]
    print("Control plane(s): " + ", ".join(n["metadata"]["name"] for n in control_planes))
    if input("Confirm this is BlogApp dev by typing blogapp-dev: ").strip() != "blogapp-dev":
        raise SystemExit("Cancelled.")
    kubectl("get", "namespace", namespace)
    if kubectl("-n", namespace, "get", "secret", name,
               "--ignore-not-found", "-o", "name"):
        print("Secret already exists; keeping the current token.")
        return
    warnings.simplefilter("error", getpass.GetPassWarning)
    token = getpass.getpass("Paste only the Tunnel token (hidden): ").strip()
    if not token or token == "..." or any(c.isspace() for c in token):
        raise SystemExit("Paste only the token without the Docker command.")
    secret = {
        "apiVersion": "v1", "kind": "Secret",
        "metadata": {"name": name, "namespace": namespace},
        "type": "Opaque", "stringData": {"token": token},
    }
    kubectl("create", "-f", "-", "-o", "name", input_text=json.dumps(secret))
    print("Created cloudflare-tunnel/cloudflared-token. No Deployment was changed.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError, getpass.GetPassWarning):
        raise SystemExit("Cancelled.")
