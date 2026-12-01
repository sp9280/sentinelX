# SentinelX Security Threat Model

## Protected Assets
- User credentials, refresh token families, organization API credentials, ingestion source keys
- Security events, incident evidence, asset inventory, threat intelligence, audit logs

## Key Threats & Mitigations
1. **Broken Access Control / Cross-Tenant Leakage**: Every protected endpoint enforces an explicit permission key (`events.read`, `incidents.manage`, etc.) and derives `organization_id` strictly from the authenticated user's membership or source credential.
2. **Credential Theft & Token Replay**: Passwords hashed with Argon2id; access tokens are short-lived (15 min); refresh tokens are stored as SHA-256 hashes with family tracking and reuse detection that revokes the entire token family.
3. **Malicious Event Payloads / Code Execution**: Logs are treated as untrusted data. Detection rules use a constrained JSON AST/operator allowlist—no `eval`, `exec`, SQL fragments, or shell execution.
4. **SSRF via Threat Feeds**: Feed imports validate URLs against private/loopback/link-local IP ranges and restrict schemes to HTTPS/JSON fixtures.
5. **Audit Tampering & Secret Exposure**: Audit logs are append-only from application services; passwords, tokens, and authorization headers are redacted before persistence or logging.
