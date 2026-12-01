PERMISSIONS: dict[str, str] = {
    "dashboard.read": "View dashboards",
    "users.read": "View organization users",
    "users.manage": "Invite, deactivate, and manage users",
    "assets.read": "View assets",
    "assets.manage": "Register and update assets",
    "events.read": "Search security events",
    "events.ingest": "Submit events through an authorized integration",
    "rules.read": "View detection rules",
    "rules.manage": "Create and change detection rules",
    "incidents.read": "View incidents",
    "incidents.manage": "Assign and change incident state",
    "intelligence.read": "View threat indicators",
    "intelligence.manage": "Manage threat indicators",
    "audit.read": "View audit history",
    "reports.create": "Generate reports",
    "settings.manage": "Change organization settings",
}

ALL_PERMISSION_KEYS = list(PERMISSIONS.keys())

SYSTEM_ROLES: dict[str, dict] = {
    "Platform Owner": {
        "description": "Platform-wide configuration and operational oversight",
        "permissions": ALL_PERMISSION_KEYS,
    },
    "Organization Owner": {
        "description": "Manage organization, users, and settings",
        "permissions": ALL_PERMISSION_KEYS,
    },
    "Security Administrator": {
        "description": "Configure assets, integrations, detection rules, and access",
        "permissions": [
            "dashboard.read",
            "users.read",
            "assets.read",
            "assets.manage",
            "events.read",
            "events.ingest",
            "rules.read",
            "rules.manage",
            "incidents.read",
            "incidents.manage",
            "intelligence.read",
            "intelligence.manage",
            "audit.read",
            "reports.create",
            "settings.manage",
        ],
    },
    "Security Analyst": {
        "description": "Review events, investigate incidents, add notes, and assign work",
        "permissions": [
            "dashboard.read",
            "users.read",
            "assets.read",
            "events.read",
            "rules.read",
            "incidents.read",
            "incidents.manage",
            "intelligence.read",
            "intelligence.manage",
            "reports.create",
        ],
    },
    "Read-Only Auditor": {
        "description": "View permitted events, incidents, reports, and audit history",
        "permissions": [
            "dashboard.read",
            "users.read",
            "assets.read",
            "events.read",
            "rules.read",
            "incidents.read",
            "intelligence.read",
            "audit.read",
        ],
    },
    "Ingestion Agent": {
        "description": "Submit events for authorized sources; no interactive UI access",
        "permissions": ["events.ingest"],
    },
}
