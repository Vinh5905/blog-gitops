"""Offline regression checks for the interactive Secret bootstrap boundary."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import types
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/bootstrap-cloudflared-secret.py"


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.module = types.ModuleType("bootstrap_test")
        exec(compile(SCRIPT.read_text(), str(SCRIPT), "exec"), self.module.__dict__)

    def test_noninteractive_input_is_rejected_before_cluster_access(self):
        with patch.object(self.module.sys.stdin, "isatty", return_value=False), \
                patch.object(self.module, "kubectl") as api:
            with self.assertRaises(SystemExit):
                self.module.main()
            api.assert_not_called()

    def run_bootstrap(self, existing="", confirmation="blogapp-dev"):
        nodes = json.dumps({"items": [{"metadata": {"name": "dev-control-plane",
                            "labels": {"node-role.kubernetes.io/control-plane": ""}}}]})
        responses = [nodes, "namespace/cloudflare-tunnel", existing, "secret/cloudflared-token"]
        with patch.object(self.module.sys.stdin, "isatty", return_value=True), \
                patch.object(Path, "is_file", return_value=True), \
                patch("builtins.input", return_value=confirmation), \
                patch.object(self.module.getpass, "getpass", return_value="dummy-test-token") as prompt, \
                patch.object(self.module, "kubectl", side_effect=responses) as api, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            if confirmation != "blogapp-dev":
                with self.assertRaises(SystemExit):
                    self.module.main()
            else:
                self.module.main()
            return api, prompt, output.getvalue()

    def test_existing_secret_is_preserved_without_prompting_for_token(self):
        api, prompt, _ = self.run_bootstrap(existing="secret/cloudflared-token")
        prompt.assert_not_called()
        self.assertEqual(api.call_count, 3)

    def test_wrong_cluster_confirmation_prevents_secret_creation(self):
        api, prompt, _ = self.run_bootstrap(confirmation="other-cluster")
        prompt.assert_not_called()
        self.assertEqual(api.call_count, 1)

    def test_token_is_sent_in_stdin_and_not_printed(self):
        api, _, output = self.run_bootstrap()
        call = api.call_args
        self.assertEqual(call.args, ("create", "-f", "-", "-o", "name"))
        secret = json.loads(call.kwargs["input_text"])
        self.assertEqual(secret["metadata"], {"name": "cloudflared-token", "namespace": "cloudflare-tunnel"})
        self.assertEqual(secret["stringData"]["token"], "dummy-test-token")
        self.assertNotIn("dummy-test-token", output)

    def test_api_error_does_not_echo_secret(self):
        error = subprocess.CompletedProcess([], 1, "", "server error: dummy-test-token")
        with patch.object(self.module.subprocess, "run", return_value=error):
            with self.assertRaises(SystemExit) as caught:
                self.module.kubectl("create", "-f", "-", input_text="dummy-test-token")
            self.assertNotIn("dummy-test-token", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
