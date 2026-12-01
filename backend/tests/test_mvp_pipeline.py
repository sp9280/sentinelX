import pytest

from tests.conftest import login_user


@pytest.mark.asyncio
async def test_full_mvp_event_to_incident_workflow(client, seeded_env):
    owner = await login_user(client, seeded_env["owner_a_email"], seeded_env["password"])
    analyst = await login_user(client, seeded_env["analyst_a_email"], seeded_env["password"])
    owner_headers = {"Authorization": f"Bearer {owner['access_token']}"}
    analyst_headers = {"Authorization": f"Bearer {analyst['access_token']}"}

    # 1. Register an asset
    asset_resp = await client.post(
        "/api/v1/assets",
        json={"hostname": "prod-web-01", "ip_address": "198.51.100.10", "criticality": "high"},
        headers=owner_headers,
    )
    assert asset_resp.status_code == 201
    asset_resp.json()["id"]

    # 2. Create ingestion source + key
    src_resp = await client.post(
        "/api/v1/assets/sources",
        json={"name": "web-auth-agent", "source_type": "generic_json"},
        headers=owner_headers,
    )
    assert src_resp.status_code == 201
    source_key = src_resp.json()["raw_source_key"]
    assert source_key.startswith("sxsrc_")

    # 3. Create & enable a detection rule (threshold = 3 within 300s)
    rule_resp = await client.post(
        "/api/v1/detection/rules",
        json={
            "name": "SSH Brute Force Test",
            "severity": "high",
            "enabled": True,
            "cooldown_seconds": 60,
            "conditions": {
                "event_type": "authentication.failure",
                "group_by": ["source_ip"],
                "threshold": 3,
                "window_seconds": 300,
            },
        },
        headers=owner_headers,
    )
    assert rule_resp.status_code == 201

    # 4. Add a Threat Indicator (IOC)
    ioc_resp = await client.post(
        "/api/v1/intelligence/indicators",
        json={
            "indicator_type": "ip",
            "value": "192.0.2.99",
            "confidence": 90,
            "status": "SUSPICIOUS",
        },
        headers=owner_headers,
    )
    assert ioc_resp.status_code == 201

    # 5. Ingest 3 matching events + 1 duplicate
    batch = [
        {
            "event_type": "authentication.failure",
            "event_category": "authentication",
            "severity": "medium",
            "source_event_id": f"ev-{i}",
            "actor": "admin-user",
            "source_ip": "192.0.2.99",
            "asset_hostname": "prod-web-01",
            "payload": {"service": "ssh", "password": "secret-should-be-redacted"},
        }
        for i in range(3)
    ]
    ingest_resp = await client.post(
        "/api/v1/events/ingest",
        json={"events": batch},
        headers={"X-Source-Key": source_key},
    )
    assert ingest_resp.status_code == 202
    assert ingest_resp.json()["accepted"] == 3
    assert ingest_resp.json()["duplicates"] == 0

    # Re-ingest same batch -> all 3 deduplicated
    dup_resp = await client.post(
        "/api/v1/events/ingest",
        json={"events": batch},
        headers={"X-Source-Key": source_key},
    )
    assert dup_resp.status_code == 202
    assert dup_resp.json()["accepted"] == 0
    assert dup_resp.json()["duplicates"] == 3

    # 6. Verify events in Event Explorer & secret redaction
    events_resp = await client.get("/api/v1/events", headers=analyst_headers)
    assert events_resp.status_code == 200
    assert events_resp.json()["total"] == 3
    assert events_resp.json()["items"][0]["payload"]["password"] == "[REDACTED]"

    # 7. Verify IOC matches recorded
    matches_resp = await client.get("/api/v1/intelligence/matches", headers=analyst_headers)
    assert matches_resp.status_code == 200
    assert len(matches_resp.json()) == 3

    # 8. Verify Incident was automatically created
    inc_resp = await client.get("/api/v1/incidents", headers=analyst_headers)
    assert inc_resp.status_code == 200
    incidents = inc_resp.json()
    assert len(incidents) == 1
    inc_id = incidents[0]["id"]
    assert incidents[0]["status"] == "NEW"

    # 9. Analyst cannot do invalid transition NEW -> CLOSED directly
    bad_trans = await client.post(
        f"/api/v1/incidents/{inc_id}/transition",
        json={"status": "CLOSED"},
        headers=analyst_headers,
    )
    assert bad_trans.status_code == 422

    # 10. Analyst investigates, adds note, and resolves incident
    t1 = await client.post(
        f"/api/v1/incidents/{inc_id}/transition",
        json={"status": "INVESTIGATING"},
        headers=analyst_headers,
    )
    assert t1.status_code == 200
    assert t1.json()["status"] == "INVESTIGATING"

    note = await client.post(
        f"/api/v1/incidents/{inc_id}/notes",
        json={"content": "Blocked 192.0.2.99 at edge firewall."},
        headers=analyst_headers,
    )
    assert note.status_code == 201

    t2 = await client.post(
        f"/api/v1/incidents/{inc_id}/transition",
        json={"status": "RESOLVED", "reason": "Mitigated"},
        headers=analyst_headers,
    )
    assert t2.status_code == 200
    assert t2.json()["status"] == "RESOLVED"

    # 11. Timeline & Audit & Analytics & CSV Report
    tl = await client.get(f"/api/v1/incidents/{inc_id}/timeline", headers=analyst_headers)
    assert tl.status_code == 200
    assert len(tl.json()) >= 4

    audit = await client.get("/api/v1/audit", headers=owner_headers)
    assert audit.status_code == 200
    assert audit.json()["total"] >= 5

    overview = await client.get("/api/v1/analytics/overview", headers=analyst_headers)
    assert overview.status_code == 200
    assert overview.json()["total_events"] == 3
    assert overview.json()["total_incidents"] == 1

    rep = await client.post(
        "/api/v1/reports",
        json={"report_type": "incident_summary"},
        headers=analyst_headers,
    )
    assert rep.status_code == 201
    dl = await client.get(
        f"/api/v1/reports/{rep.json()['id']}/download",
        headers=analyst_headers,
    )
    assert dl.status_code == 200
    assert "SSH Brute Force Test" in dl.text
