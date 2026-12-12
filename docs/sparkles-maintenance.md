# Managed OAuth dependency migration

**Keywords:** ring-doorbell oauthlib 4 aiohttp encode_basic_auth pack-evidence API keys security fork

## Ring source and consumers

Base: upstream 0.9.14, `28fd01c47130350614d555b3b4e360aa9a9e4c71`. This patch allows OAuthlib 4.0.1+, aiohttp 3.14.5+, and Python 3.11+. Explicit Basic authorization preserves the former client-id/empty-secret wire value without deprecated `BasicAuth`. Public version remains 0.9.14; install the full fork Git SHA. Both consumers must agree: server `shell-tools/requirements/pack-evidence.txt` and workstation control-plane `scripts/api-keys.py`. Actions stays disabled; fleet hooks run locally.

## Dependency consumers

- `auth.py` uses `oauthlib` and `aiohttp` for authorization and API requests. The CLI uses `asyncclick`. Doorbell recordings use `aiofiles`, and the generic device code uses `pytz` for time zones.
- The listener receives notifications via `firebase-messaging`. Both listener startup and WebRTC negotiation use `async-timeout`. WebRTC signaling uses `websockets`. The stream and utility modules import `typing-extensions`.
- Tests run with `pytest-asyncio` and use `pytest-mock` for the shared mocker fixture. HTTP fixtures register URLs with `aioresponses`. Listener expiry tests use `pytest-freezer`. The default configuration uses `pytest-socket` to block external sockets. The coverage workflow uses `pytest-cov`.
- Run `ruff` for local lint and `mypy` for type checking. OAuth, timezone and recording checks use `types-oauthlib`, `types-pytz` and `types-aiofiles` respectively. Documentation builds use `sphinx` with `myst-parser` for Markdown and `sphinx-rtd-theme` for HTML.

## Ring qualification and deployment

The development group pins the qualified aioresponses fork. Use `uv sync --group dev`, build an installed wheel from clean committed source, and run all tests with warnings as errors and sockets disabled. Keep source SHA, wheel hash, exact graph and JUnit results. OAuth compatibility tests use real OAuthlib/Auth behavior with intercepted HTTP: password/OTP, expiration refresh, bearer retry, invalid grant, HTTP errors and caller-owned session lifetime. Never authenticate to Ring or access cameras as a qualification test.

Audit every candidate package with zero omissions. Follow the shared tools `systemd/README.md` Python environment cutover procedure: prepare a permanent candidate, pause consumer timers, verify consumers idle, select atomically, probe CLI/imports and restore timers. Preserve the previous environment for rollback. Do not invoke production evidence jobs as a smoke test. When upstream supports the secure graph, qualify it and replace both fork pins in one change.

## Upstream checks

- 2026-12-12: upstream 0.11.1 does not qualify. Its graph and audit pass, but it still uses the `BasicAuth` path that aiohttp 3.14 deprecates, and it no longer raises `Requires2FAError` for a 2FA-required response. Both forks stay. Details and the re-run recipe: `upstream-check-2026-12-12.md`.
