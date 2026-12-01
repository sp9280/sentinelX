import random
from datetime import UTC, datetime, timedelta
from typing import Any

# Uses RFC 5737 documentation IP ranges only
DOC_IPS = ["192.0.2.10", "192.0.2.45", "198.51.100.23", "198.51.100.77", "203.0.113.15"]
ACTORS = ["alice.ops", "bob.sre", "svc-backup", "admin-breakglass", "demo-user"]


def generate_synthetic_events(
    *,
    scenario: str = "mixed_baseline",
    count: int = 25,
    seed: int = 42,
    asset_hostname: str | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    now = datetime.now(UTC)
    events: list[dict[str, Any]] = []

    for i in range(count):
        occurred = now - timedelta(seconds=(count - i) * 15)
        event_id = f"fixture-{scenario}-{seed}-{i:05d}"

        if scenario == "brute_force_ssh":
            ev = {
                "event_type": "authentication.failure",
                "event_category": "authentication",
                "severity": "medium",
                "source": "linux-auth-fixture",
                "source_event_id": event_id,
                "occurred_at": occurred.isoformat(),
                "actor": {"type": "user", "name": "admin-breakglass"},
                "source_ip": "192.0.2.99",
                "destination_ip": "198.51.100.10",
                "asset_hostname": asset_hostname,
                "payload": {"result": "failure", "reason": "invalid_password", "service": "ssh"},
            }
        elif scenario == "privilege_escalation":
            ev = {
                "event_type": "privilege.change",
                "event_category": "system",
                "severity": "high",
                "source": "linux-audit-fixture",
                "source_event_id": event_id,
                "occurred_at": occurred.isoformat(),
                "actor": {"type": "user", "name": rng.choice(ACTORS)},
                "source_ip": rng.choice(DOC_IPS),
                "asset_hostname": asset_hostname,
                "payload": {"action": "sudo_grant", "target_role": "wheel"},
            }
        else:
            kind = rng.choices(
                [
                    ("authentication.success", "authentication", "informational"),
                    ("authentication.failure", "authentication", "medium"),
                    ("network.connection", "network", "low"),
                    ("service.stopped", "system", "high"),
                    ("database.auth_failure", "database", "high"),
                    ("application.error", "application", "medium"),
                ],
                weights=[35, 25, 15, 10, 10, 5],
            )[0]
            ev = {
                "event_type": kind[0],
                "event_category": kind[1],
                "severity": kind[2],
                "source": "synthetic-generator",
                "source_event_id": event_id,
                "occurred_at": occurred.isoformat(),
                "actor": {"type": "user", "name": rng.choice(ACTORS)},
                "source_ip": rng.choice(DOC_IPS),
                "destination_ip": "198.51.100.10",
                "asset_hostname": asset_hostname,
                "payload": {"scenario": scenario, "sequence": i},
            }
        events.append(ev)

    return events
