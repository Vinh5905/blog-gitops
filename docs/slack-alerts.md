# BlogApp dev alerts in Slack

Alertmanager sends BlogApp alerts to the Slack incoming webhook associated with
`#blogapp-dev-alerts`. The webhook URL stays outside Git.

## Configuration

- `platform/applications/dev/platform-monitoring-dev.yml` defines the `slack-dev`
  receiver and mounts Secret `monitoring-slack-webhook` into Alertmanager.
- The receiver reads key `webhook-url` from
  `/etc/alertmanager/secrets/monitoring-slack-webhook/webhook-url`.
- Only alerts with `namespace=blogapp-dev` and `environment=dev` use this receiver.
  Other alerts use the existing null receiver. The Watchdog route remains null.
- Notifications include firing and resolved states. Grouping uses namespace,
  alert name, application and job; group wait is 30 seconds, group interval is
  five minutes and repeat interval is four hours.
- `tplConfig: false` preserves Alertmanager message templates during Helm render.
  The pinned chart's default inhibition rules are retained.

## Bootstrap and deployment

1. Create the Slack app and an incoming webhook for `#blogapp-dev-alerts`.
   The webhook determines the destination channel.
2. After reviewing the script, run `scripts/bootstrap-slack-secret.py` with
   Python 3 in an interactive SSM session on the dev control plane. Use the
   script from the reviewed commit. It requires passwordless sudo for kubectl.
3. Paste the webhook URL at the hidden prompt. The script creates the Opaque
   Secret in namespace `monitoring`, passing its contents through kubectl stdin.
   It does not print the URL, put it in command arguments or write it to a file.
4. If the Secret already exists, the script keeps it without prompting. This
   script does not rotate an existing webhook.
5. Create the Secret before manually syncing `platform-monitoring-dev` after
   merge. The monitoring stack remains manually synced while it is being
   completed. A missing Secret can prevent the Alertmanager Pod from starting.
6. Wait for Alertmanager to become Ready and verify its loaded configuration and
   notification metrics before testing firing/resolved delivery in Slack.

The bootstrap script creates runtime credentials; Git alone cannot restore this
Secret after loss of the cluster. Keep a secure copy of the webhook or create a
replacement in Slack and bootstrap it during recovery. Revoke and replace a leaked
webhook through Slack. Never commit its URL or a plaintext Secret manifest.

## Scope of validation

Before commit, validate Python syntax and bootstrap behavior without real
credentials. Render kube-prometheus-stack 94.2.2 and verify the Secret mount,
receiver, route matchers, notification templates and inherited inhibition rules.
Validate the rendered Alertmanager configuration with amtool. These checks do
not create the runtime Secret or prove delivery; a controlled firing/resolved
test is still required after deployment.

Validation on 2026-12-03 passed Python syntax and five mocked bootstrap behavior
checks, chart archive SHA-256 verification, Helm render, and amtool configuration
and routing checks. SSM command `a455279e-8099-4c6d-911a-33a3b6dbb63e` returned
Success: BlogApp dev routed to `slack-dev`; another namespace, another environment
and Watchdog routed to `null`. The amtool check used an isolated temporary copy
and a fake webhook URL, sent no notifications and changed no live configuration.

References: [Slack incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
and [Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/#slack_config).
