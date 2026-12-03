#!/usr/bin/env python3
import getpass
import json
import re
import subprocess
import sys


def kubectl(*args, input_text=None):
    result = subprocess.run(
        [
            "sudo", "-n", "/usr/bin/kubectl",
            "--kubeconfig=/etc/kubernetes/admin.conf",
            "--request-timeout=20s",
            *args,
        ],
        input=input_text,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )

    if result.returncode:
        # Không in nội dung request có thể chứa webhook.
        raise SystemExit(
            "kubectl failed. Check Kubernetes connectivity and permissions."
        )

    return result.stdout.strip()


def main():
    namespace = "monitoring"
    name = "monitoring-slack-webhook"

    kubectl("get", "namespace", namespace)

    existing = kubectl(
        "-n", namespace, "get", "secret", name,
        "--ignore-not-found", "-o", "name",
    )

    if existing:
        print(f"{existing} already exists; keeping existing credentials.")
        return

    if not sys.stdin.isatty():
        raise SystemExit(
            "Run this script directly in an interactive SSM session."
        )

    webhook = getpass.getpass("Slack webhook URL: ").strip()

    if not re.fullmatch(
        r"https://hooks\.slack\.com/services/"
        r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+",
        webhook,
    ):
        raise SystemExit("Invalid Slack incoming webhook URL.")

    secret = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {
            "name": name,
            "namespace": namespace,
        },
        "type": "Opaque",
        "stringData": {
            "webhook-url": webhook,
        },
    }

    print(kubectl(
        "create", "-f", "-", "-o", "name",
        input_text=json.dumps(secret),
    ))


if __name__ == "__main__":
    main()