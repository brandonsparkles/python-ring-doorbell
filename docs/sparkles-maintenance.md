# Managed OAuth dependency migration

**Keywords:** ring-doorbell oauthlib 4 aiohttp encode_basic_auth pack-evidence API keys security fork

## Ring source and consumers

Base: upstream 0.9.14, `28fd01c47130350614d555b3b4e360aa9a9e4c71`. This patch allows OAuthlib 4.0.1+, aiohttp 3.14.5+, and Python 3.11+. Explicit Basic authorization preserves the former client-id/empty-secret wire value without deprecated `BasicAuth`. Public version remains 0.9.14; install the full fork Git SHA. Both consumers must agree: server `shell-tools/requirements/pack-evidence.txt` and workstation control-plane `scripts/api-keys.py`. Actions stays disabled; fleet hooks run locally.

## Ring qualification and deployment

The development group pins the qualified aioresponses fork. Use `uv sync --group dev`, build an installed wheel from clean committed source, and run all tests with warnings as errors and sockets disabled. Keep source SHA, wheel hash, exact graph and JUnit results. OAuth compatibility tests use real OAuthlib/Auth behavior with intercepted HTTP: password/OTP, expiration refresh, bearer retry, invalid grant, HTTP errors and caller-owned session lifetime. Never authenticate to Ring or access cameras as a qualification test.

Audit every candidate package with zero omissions. Follow the shared tools `systemd/README.md` Python environment cutover procedure: prepare a permanent candidate, pause consumer timers, verify consumers idle, select atomically, probe CLI/imports and restore timers. Preserve the previous environment for rollback. Do not invoke production evidence jobs as a smoke test. When upstream supports the secure graph, qualify it and replace both fork pins in one change.
