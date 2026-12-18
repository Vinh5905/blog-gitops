"""Test the rendered BlogApp alert rules offline with pinned promtool."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import yaml

IMAGE = (
    "prom/prometheus@sha256:"
    "e04987641b57704f408e31f6373ba4138ecf27cb4a165d24aabb6c38fddd0f06"
)

SERVICES = (
    "api-gateway-server",
    "userauthservice",
    "postservice",
    "commentservice",
)

AVAILABILITY = "BlogAppMetricsUnavailable"
ERROR_RATE = "BlogAppHighHttp5xxRate"
LATENCY = "BlogAppHighHttpLatency"
ALERTS = (AVAILABILITY, ERROR_RATE, LATENCY)


def series(metric, values, **labels):
    selector = ",".join(
        f"{key}={json.dumps(value)}"
        for key, value in labels.items()
    )
    return {
        "series": metric + "{" + selector + "}",
        "values": values,
    }


def up(values="1x40", missing=()):
    return [
        series(
            "up",
            values,
            namespace="blogapp-dev",
            endpoint="management",
            job=name,
        )
        for name in SERVICES
        if name not in missing
    ]


def availability_alert(job, absent=False):
    labels = {
        "namespace": "blogapp-dev",
        "job": job,
        "severity": "warning",
        "environment": "dev",
    }

    if absent:
        labels["endpoint"] = "management"

    return {
        "exp_labels": labels,
        "exp_annotations": {
            "summary": f"Metrics unavailable for {job}",
            "description": (
                "Prometheus has been unable to collect metrics from "
                "any discovered target, or has no target, for "
                f"{job} in namespace blogapp-dev for at least two minutes."
            ),
        },
    }


def http_alert(alert):
    if alert == ERROR_RATE:
        summary = "High HTTP 5xx rate for postservice"
        description = (
            "HTTP 5xx responses exceed 5% of requests for postservice "
            "in blogapp-dev. The five-minute window contains at least "
            "approximately 20 requests, and the condition has persisted "
            "for two minutes."
        )
    else:
        summary = "High HTTP latency for postservice"
        description = (
            "Estimated HTTP p95 latency exceeds one second for postservice "
            "in blogapp-dev. The five-minute window contains at least "
            "approximately 20 requests, and the condition has persisted "
            "for five minutes."
        )

    return {
        "exp_labels": {
            "namespace": "blogapp-dev",
            "application": "postservice",
            "severity": "warning",
            "environment": "dev",
        },
        "exp_annotations": {
            "summary": summary,
            "description": description,
        },
    }


def counter(
    status,
    values,
    uri="/api/post/getAllPosts",
    namespace="blogapp-dev",
    instance="pod-a",
):
    return series(
        "http_server_requests_seconds_count",
        values,
        namespace=namespace,
        application="postservice",
        uri=uri,
        status=status,
        instance=instance,
    )


def histogram(
    slow_steps=40,
    increment=100,
    uri="/api/post/getAllPosts",
):
    total, fast = [0], [0]

    for step in range(1, 41):
        total.append(total[-1] + increment)
        fast.append(
            fast[-1] + (0 if step <= slow_steps else increment)
        )

    def values(samples):
        return " ".join(str(value) for value in samples)

    result = [counter("200", values(total), uri=uri)]

    for boundary, samples in (
        ("0.5", fast),
        ("1", fast),
        ("2", total),
        ("+Inf", total),
    ):
        result.append(
            series(
                "http_server_requests_seconds_bucket",
                values(samples),
                namespace="blogapp-dev",
                application="postservice",
                uri=uri,
                status="200",
                instance="pod-a",
                le=boundary,
            )
        )

    return result


def fixture():
    tests = []

    def add(name, inputs, checkpoints):
        cases = []

        for when, firing in checkpoints:
            for alert in ALERTS:
                cases.append({
                    "eval_time": when,
                    "alertname": alert,
                    "exp_alerts": firing.get(alert, []),
                })

        tests.append({
            "name": name,
            "interval": "30s",
            "input_series": inputs,
            "alert_rule_test": cases,
        })

    add("healthy targets", up(), [("10m", {})])

    for job in SERVICES:
        inputs = up(missing=(job,)) + [
            series(
                "up",
                "0x40",
                namespace="blogapp-dev",
                endpoint="management",
                job=job,
            ),
        ]

        expected = {
            AVAILABILITY: [availability_alert(job)],
        }

        add(
            f"{job}: down requires two minutes",
            inputs,
            [("1m30s", {}), ("2m", expected)],
        )

        expected = {
            AVAILABILITY: [availability_alert(job, absent=True)],
        }

        add(
            f"{job}: missing discovery is detected",
            up(missing=(job,)),
            [("1m30s", {}), ("2m", expected)],
        )

    inputs = up(missing=("api-gateway-server",))

    for instance, value in (("blue", "0x40"), ("green", "1x40")):
        inputs.append(
            series(
                "up",
                value,
                namespace="blogapp-dev",
                endpoint="management",
                job="api-gateway-server",
                instance=instance,
            )
        )

    add(
        "one healthy blue-green target prevents availability alert",
        inputs,
        [("10m", {})],
    )

    inputs = up(missing=("postservice",)) + [
        series(
            "up",
            "0x2 1x37",
            namespace="blogapp-dev",
            endpoint="management",
            job="postservice",
        ),
    ]

    add(
        "short scrape failure never fires",
        inputs,
        [("2m", {}), ("10m", {})],
    )

    inputs = up(missing=("postservice",)) + [
        series(
            "up",
            "0x4 1x35",
            namespace="blogapp-dev",
            endpoint="management",
            job="postservice",
        ),
    ]

    add(
        "availability resolves after recovery",
        inputs,
        [
            ("2m", {
                AVAILABILITY: [availability_alert("postservice")],
            }),
            ("2m30s", {}),
        ],
    )

    high_error = {ERROR_RATE: [http_alert(ERROR_RATE)]}

    add(
        "10 percent 5xx waits two minutes",
        up() + [
            counter("200", "0+9x40"),
            counter("500", "0+1x40"),
        ],
        [("2m30s", {}), ("3m", high_error), ("10m", high_error)],
    )

    add(
        "4 percent 5xx stays below threshold",
        up() + [
            counter("200", "0+96x40"),
            counter("500", "0+4x40"),
        ],
        [("10m", {})],
    )

    add(
        "high error ratio at low traffic is suppressed",
        up() + [
            counter("200", "0x40"),
            counter("500", "0+1x40"),
        ],
        [("10m", {})],
    )

    add(
        "20 requests gate needs a complete window",
        up() + [
            counter("200", "0+1x40"),
            counter("500", "0+1x40"),
        ],
        [("6m30s", {}), ("7m", high_error)],
    )

    add(
        "zero requests does not fire",
        up() + [
            counter("200", "0x40"),
            counter("500", "0x40"),
        ],
        [("10m", {})],
    )

    add(
        "401 is not a server error",
        up() + [counter("401", "0+100x40")],
        [("10m", {})],
    )

    add(
        "management 5xx is excluded",
        up() + [
            counter("200", "0+10x40"),
            counter("500", "0+100x40", uri="/actuator/health"),
        ],
        [("10m", {})],
    )

    add(
        "other namespaces are excluded",
        up() + [
            counter("500", "0+100x40", namespace="blogapp-staging"),
        ],
        [("10m", {})],
    )

    add(
        "pod aggregation is weighted by request count",
        up() + [
            counter("500", "0+1x40"),
            counter("200", "0+99x40", instance="pod-b"),
        ],
        [("10m", {})],
    )

    add(
        "short error burst does not fire",
        up() + [
            counter("200", "0+18x40"),
            counter("500", "0 2x39"),
        ],
        [("3m", {}), ("10m", {})],
    )

    add(
        "counter reset preserves server error detection",
        up() + [
            counter("200", "0+9x10 0+9x29"),
            counter("500", "0+1x10 0+1x29"),
        ],
        [("10m", high_error)],
    )

    high_latency = {LATENCY: [http_alert(LATENCY)]}

    add(
        "p95 over one second waits five minutes",
        up() + histogram(),
        [("5m", {}), ("5m30s", high_latency), ("10m", high_latency)],
    )

    add(
        "fast p95 stays healthy",
        up() + histogram(slow_steps=0),
        [("10m", {})],
    )

    add(
        "high p95 at low traffic is suppressed",
        up() + histogram(increment=1),
        [("10m", {})],
    )

    add(
        "management latency is excluded",
        up() + histogram(uri="/actuator/health"),
        [("10m", {})],
    )

    add(
        "short latency spike does not fire",
        up() + histogram(slow_steps=1),
        [("5m30s", {}), ("10m", {})],
    )

    add(
        "latency alert resolves after recovery",
        up() + histogram(slow_steps=16),
        [("6m", high_latency), ("15m", {})],
    )

    return {
        "rule_files": ["rules.yaml"],
        "evaluation_interval": "30s",
        "tests": tests,
    }


def main():
    root = Path(__file__).resolve().parents[1]

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "manifest",
        nargs="?",
        type=Path,
        default=root / "platform/manifests/dev/monitoring/blogapp-alerts.yaml",
    )
    args = parser.parse_args()

    matches = [
        item
        for item in yaml.safe_load_all(
            args.manifest.read_text(encoding="utf-8-sig")
        )
        if isinstance(item, dict)
        and item.get("kind") == "PrometheusRule"
        and item.get("metadata", {}).get("name") == "blogapp-alerts"
        and item.get("metadata", {}).get("namespace") == "monitoring"
    ]

    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one monitoring/blogapp-alerts PrometheusRule"
        )

    groups = matches[0]["spec"]["groups"]
    names = [
        rule["alert"]
        for group in groups
        for rule in group["rules"]
    ]

    if len(names) != len(ALERTS) or set(names) != set(ALERTS):
        raise ValueError("Unexpected BlogApp alert set")

    tests = fixture()
    pressure = [
        item for item in yaml.safe_load_all(args.manifest.read_text(encoding="utf-8-sig"))
        if item and item.get("kind") == "PrometheusRule"
        and item["metadata"]["name"] == "blogapp-node-pressure"
    ]
    if len(pressure) != 1:
        raise ValueError("Missing node pressure alerts")
    groups.extend(pressure[0]["spec"]["groups"])
    low = pressure[0]["spec"]["groups"][0]["rules"][0]
    tests["tests"].append({
        "interval": "1m",
        "input_series": [{
            "series": 'node_memory_MemAvailable_bytes{instance="worker-a"}',
            "values": "536870912 314572800 314572800 314572800 536870912",
        }],
        "alert_rule_test": [
            {"eval_time": t, "alertname": "BlogAppNodeLowMemory", "exp_alerts": alerts}
            for t, alerts in [
                ("2m", []),
                ("3m", [{
                    "exp_labels": {**low["labels"], "instance": "worker-a"},
                    "exp_annotations": {
                        "summary": "Memory available on worker-a",
                        "description": low["annotations"]["description"],
                    },
                }]),
                ("4m", []),
            ]
        ],
    })

    with tempfile.TemporaryDirectory(
        prefix="blogapp-alert-tests-"
    ) as directory:
        path = Path(directory)

        (path / "rules.yaml").write_text(
            json.dumps({"groups": groups}),
            encoding="utf-8",
        )
        (path / "tests.yaml").write_text(
            json.dumps(tests),
            encoding="utf-8",
        )

        # Allow non-root promtool to read temporary inputs on Linux.
        path.chmod(0o755)
        (path / "rules.yaml").chmod(0o644)
        (path / "tests.yaml").chmod(0o644)

        command = [
            "docker", "run", "--rm", "--network", "none",
            "--mount",
            f"type=bind,source={path.resolve()},target=/review,readonly",
            "--workdir", "/review",
            "--entrypoint", "/bin/promtool",
            IMAGE,
        ]

        for arguments in (
            ["check", "rules", "rules.yaml"],
            ["test", "rules", "tests.yaml"],
        ):
            subprocess.run(
                command + arguments,
                check=True,
                timeout=180,
            )

    print(
        f"PASS: {len(tests['tests'])} alert scenarios; "
        "live cluster was not accessed"
    )


if __name__ == "__main__":
    main()
