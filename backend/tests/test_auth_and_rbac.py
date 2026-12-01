import pytest

from tests.conftest import login_user


@pytest.mark.asyncio
async def test_login_refresh_rotation_and_reuse_detection(client, seeded_env):
    tokens = await login_user(client, seeded_env["owner_a_email"], seeded_env["password"])
    assert tokens["access_token"]
    assert "dashboard.read" in tokens["permissions"]

    # /auth/me works with access token
    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["organization"]["slug"] == "org-alpha"

    # Rotate refresh token
    ref1 = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert ref1.status_code == 200
    new_refresh = ref1.json()["refresh_token"]
    assert new_refresh != tokens["refresh_token"]

    # Reusing the old refresh token must fail and revoke the family
    reuse = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reuse.status_code == 401

    # Even the rotated token from that compromised family is now revoked
    after_reuse = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_refresh},
    )
    assert after_reuse.status_code == 401


@pytest.mark.asyncio
async def test_rbac_permissions_and_cross_tenant_isolation(client, seeded_env):
    owner_a = await login_user(client, seeded_env["owner_a_email"], seeded_env["password"])
    auditor_a = await login_user(client, seeded_env["auditor_a_email"], seeded_env["password"])
    owner_b = await login_user(client, seeded_env["owner_b_email"], seeded_env["password"])

    # Auditor cannot create assets (requires assets.manage)
    forbidden = await client.post(
        "/api/v1/assets",
        json={"hostname": "unauthorized-host"},
        headers={"Authorization": f"Bearer {auditor_a['access_token']}"},
    )
    assert forbidden.status_code == 403

    # Owner A creates an asset in Org A
    created = await client.post(
        "/api/v1/assets",
        json={"hostname": "alpha-db-01", "criticality": "critical"},
        headers={"Authorization": f"Bearer {owner_a['access_token']}"},
    )
    assert created.status_code == 201
    asset_id = created.json()["id"]

    # Owner B cannot see or access Org A's asset
    list_b = await client.get(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {owner_b['access_token']}"},
    )
    assert list_b.status_code == 200
    assert list_b.json() == []

    get_b = await client.get(
        f"/api/v1/assets/{asset_id}",
        headers={"Authorization": f"Bearer {owner_b['access_token']}"},
    )
    assert get_b.status_code == 404
