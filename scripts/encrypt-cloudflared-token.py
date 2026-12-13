#!/usr/bin/env python3
"""Prompt locally and encrypt a Tunnel Secret with the repo's public age key."""

import getpass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import warnings


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "secrets/dev/cloudflared-token.enc.yaml"


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run directly in an interactive terminal on your Mac.")
    if OUTPUT.exists():
        raise SystemExit("Encrypted token already exists; keeping the existing file.")
    sops = shutil.which("sops")
    if not sops:
        raise SystemExit("sops is required.")
    recipients = sorted(set(re.findall(
        r"\bage1[0-9a-z]+\b", (ROOT / ".sops.yaml").read_text()
    )))
    if not recipients:
        raise SystemExit("No public age recipient found in .sops.yaml.")

    warnings.simplefilter("error", getpass.GetPassWarning)
    token = getpass.getpass("Paste only the Tunnel token (hidden): ").strip()
    if not token or token == "..." or any(c.isspace() for c in token):
        raise SystemExit("Paste only the token, without the Docker command.")
    secret = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {
            "name": "cloudflared-token",
            "namespace": "cloudflare-tunnel",
        },
        "type": "Opaque",
        "stringData": {"token": token},
    }
    result = subprocess.run(
        [sops, "--encrypt", "--age", ",".join(recipients),
         "--filename-override", str(OUTPUT.relative_to(ROOT)),
         "--encrypted-regex", "^(data|stringData)$",
         "--input-type", "json", "--output-type", "yaml", "/dev/stdin"],
        cwd=ROOT, input=json.dumps(secret), text=True, capture_output=True,
    )
    if result.returncode:
        raise SystemExit("SOPS encryption failed. No token file was written.")
    if "ENC[AES256_GCM," not in result.stdout or token in result.stdout:
        raise SystemExit("Unexpected SOPS output. No token file was written.")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(OUTPUT, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as encrypted:
        encrypted.write(result.stdout)
    print(f"Encrypted Secret saved to {OUTPUT.relative_to(ROOT)}")
    print("No cluster changes were made.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError, getpass.GetPassWarning):
        raise SystemExit("Cancelled. No token file was written.")
