#!/usr/bin/env python3
import getpass
import json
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
        raise SystemExit(result.stderr.strip() or "kubectl failed")
    return result.stdout.strip()


def main():
    namespace = "monitoring"
    name = "monitoring-grafana-admin"

    kubectl("get", "namespace", namespace)

    existing = kubectl(
        "-n", namespace, "get", "secret", name,
        "--ignore-not-found", "-o", "name",
    )
    if existing:
        print(f"{existing} already exists; keeping existing credentials.")
        return

    if not sys.stdin.isatty():
        raise SystemExit("Run this script directly in an interactive SSM session.")

    password = getpass.getpass("Grafana admin password: ")
    confirmation = getpass.getpass("Confirm password: ")

    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    secret = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {
            "name": name,
            "namespace": namespace,
        },
        "type": "Opaque",
        "stringData": {
            "admin-user": "admin",
            "admin-password": password,
        },
    }

    print(kubectl(
        "create", "-f", "-", "-o", "name",
        input_text=json.dumps(secret),
    ))


if __name__ == "__main__":
    main()