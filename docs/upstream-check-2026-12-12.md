# Upstream check: ring-doorbell 0.11.1 does not qualify (2026-12-12)

**Keywords:** ring-doorbell upstream qualification, 0.11.1, BasicAuth deprecation, Requires2FAError, pack-evidence, fork retirement

The owner approved retiring this fork and the `aioresponses` fork once upstream
supports the secure dependency graph. Upstream `ring-doorbell` 0.11.1 (released
2026-12-12) was qualified on the production host, as the unprivileged
`sparklesmagento` user, in a scratch directory against the pack-evidence graph.
It passed the dependency checks and failed the behaviour checks, so both forks stay.

## What passed

- Graph: with the fork line replaced by `ring-doorbell==0.11.1`, the 22 other pins of
  `sparkles-tools/shell-tools/requirements/pack-evidence.txt` resolve unchanged
  (aiohttp 3.14.5, oauthlib 4.0.1). Upstream adds no package and needs no other bump.
  `uv pip check` is clean.
- Audit: `pip-audit -r candidate.txt --no-deps` over all 23 packages: 0 vulnerabilities,
  0 skipped.
- Consumer API: `Auth(user_agent, token, token_updater, hardware_id)` and `Ring(auth)`
  have the signatures `pack-evidence-archiver.py` and `scripts/api-keys.py` call;
  `AuthenticationError`, `RingError`, `RingTimeout`, `Requires2FAError` import.
- Upstream's own test suite under that graph: 141 passed (with DeprecationWarnings shown).

## What failed

1. Deprecated credential path. `ring_doorbell/auth.py` in 0.11.1 still builds
   `aiohttp.BasicAuth(OAuth.CLIENT_ID, "")` and passes it as `auth=`. aiohttp 3.14.5
   answers with `DeprecationWarning: BasicAuth is deprecated and will be removed in
   aiohttp 4.0`. With warnings as errors, every token request fails: upstream's suite
   gives 16 failed, 24 passed, 101 errors. This fork sends the same credential through
   `encode_basic_auth()` in an `Authorization` header.
2. Public error contract. This fork's `tests/test_oauthlib_compatibility.py`, run against
   upstream code with warnings ignored: 3 of 6 fail.
   - `test_token_failures_keep_public_error_types[Requires2FAError]`: upstream raises
     `RingError("Missing access token in OAuth response (HTTP 401)")` where the fork
     raises `Requires2FAError`. `scripts/api-keys.py` catches `Requires2FAError` to ask
     for the 2FA code.
   - `test_real_password_grant_and_otp_headers`: the basic `Authorization` header is not
     in the request headers (upstream relies on aiohttp's `auth=` handling).
   - `test_401_refresh_keeps_response_failure_visible`: the retry reaches the network
     instead of the intercepted resource call.

## Decision

Keep the fork pins (`pack-evidence.txt:26`, `scripts/api-keys.py:4`) and both forks.
The retirement rule in `sparkles-maintenance.md` stands: return to an official release
only when it passes these checks.

## Re-run

Repeat at each upstream release. On the production host as `sparklesmagento`, in a fresh
directory under the home directory:

1. Copy `pack-evidence.txt`, replace the fork line with `ring-doorbell==<version>`, and
   run `uv pip compile --python /usr/bin/python3.12 --no-annotate --no-header` on it.
2. `uv venv` and `uv pip install --no-deps -r` that file; `uv pip check`.
3. `uvx --from pip-audit pip-audit -r <file> --no-deps -f json`.
4. Build a second venv with the same file plus `pytest pytest-asyncio pytest-mock
   pytest-socket pytest-freezer~=0.4` and this fork's `aioresponses` pin.
5. `uvx --from pip pip download ring-doorbell==<version> --no-deps --no-binary :all:`,
   extract, copy this fork's `tests/test_oauthlib_compatibility.py` into `tests/`, and
   run pytest there with `-W error` and with `-W ignore::DeprecationWarning`.

Upstream qualifies when step 5 passes under `-W error`.

Evidence of this run (audit JSON, resolved set, log, the script as run):
`/Users/brandonlind/Projects/.tmp/toolchain-simplify/ring-qual/` (scratch; may be pruned).
