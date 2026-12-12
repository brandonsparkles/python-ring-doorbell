# Copyright (C) 2026 Brandon Lind
"""Exercise real OAuth client behavior against intercepted HTTP only."""

from __future__ import annotations

from time import time
from typing import TYPE_CHECKING

import pytest
from aiohttp import ClientSession, encode_basic_auth
from aioresponses import CallbackResult, aioresponses
from ring_doorbell import Auth, AuthenticationError, Requires2FAError, RingError
from ring_doorbell.const import OAuth

if TYPE_CHECKING:
    from collections.abc import Generator


@pytest.fixture(autouse=True)
def aioresponses_mock() -> Generator[aioresponses, None, None]:
    """Replace broad fixture defaults with per-case HTTP expectations."""
    with aioresponses() as responses:
        yield responses


def token_payload(access: str = "synthetic-access") -> dict[str, str | int]:
    """Return a synthetic valid token response."""
    return {
        "access_token": access,
        "refresh_token": "synthetic-refresh",
        "token_type": "Bearer",
        "scope": "client",
        "expires_in": 3600,
    }


async def test_real_password_grant_and_otp_headers(
    aioresponses_mock: aioresponses,
) -> None:
    """Password/OTP wire payload and token callback survive OAuthlib upgrade."""
    aioresponses_mock.post(OAuth.ENDPOINT, payload=token_payload())
    updated = []
    async with ClientSession() as session:
        auth = Auth(
            "qualification", token_updater=updated.append, http_client_session=session
        )
        token = await auth.async_fetch_token(
            "synthetic-user", "synthetic-password", "123456"
        )
        assert token["access_token"] == "synthetic-access"
        assert updated == [token]
        request = next(iter(aioresponses_mock.requests.values()))[0]
        assert request.kwargs["data"] == {
            "grant_type": "password",
            "client_id": OAuth.CLIENT_ID,
            "username": "synthetic-user",
            "password": "synthetic-password",
            "scope": "client",
        }
        assert request.kwargs["headers"]["Authorization"] == encode_basic_auth(
            OAuth.CLIENT_ID, ""
        )
        assert "auth" not in request.kwargs
        assert request.kwargs["headers"]["2fa-code"] == "123456"
        assert request.kwargs["headers"]["2fa-support"] == "true"
        await auth.async_close()
        assert not session.closed


async def test_expired_token_refreshes_then_retries_with_real_bearer(
    aioresponses_mock: aioresponses,
) -> None:
    """Run actual expiry, refresh parsing and bearer injection."""
    url = "https://qualification.invalid/resource"
    expired = {**token_payload("expired-access"), "expires_at": 1}
    aioresponses_mock.post(OAuth.ENDPOINT, payload=token_payload("refreshed-access"))

    def resource_callback(_url: object, **kwargs: object) -> CallbackResult:
        headers = kwargs["headers"]
        assert isinstance(headers, dict)
        assert headers["Authorization"] == "Bearer refreshed-access"
        return CallbackResult(payload={"ok": True})

    aioresponses_mock.get(url, callback=resource_callback)
    updated = []
    async with ClientSession() as session:
        auth = Auth(
            "qualification",
            token=expired,
            token_updater=updated.append,
            http_client_session=session,
        )
        response = await auth.async_query(url)
        assert response.json() == {"ok": True}
        assert len(updated) == 1
        assert updated[0]["access_token"] == "refreshed-access"
        refresh_request = next(iter(aioresponses_mock.requests.values()))[0]
        assert refresh_request.kwargs["data"]["grant_type"] == "refresh_token"
        assert refresh_request.kwargs["data"]["refresh_token"] == "synthetic-refresh"


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        (
            {"error": "invalid_grant", "error_description": "synthetic failure"},
            AuthenticationError,
        ),
        ({"requires_2fa": True}, Requires2FAError),
    ],
)
async def test_token_failures_keep_public_error_types(
    aioresponses_mock: aioresponses,
    payload: dict[str, str | bool],
    error: type[Exception],
) -> None:
    """Real OAuth response parsing retains login and 2FA error contracts."""
    aioresponses_mock.post(OAuth.ENDPOINT, payload=payload, status=401)
    async with ClientSession() as session:
        auth = Auth("qualification", http_client_session=session)
        with pytest.raises(error):
            await auth.async_fetch_token("synthetic-user", "synthetic-password")


async def test_401_refresh_keeps_response_failure_visible(
    aioresponses_mock: aioresponses,
) -> None:
    """Refresh credentials while preserving unauthorized HTTP failure."""
    url = "https://qualification.invalid/resource"
    current = {**token_payload(), "expires_at": time() + 3600}
    aioresponses_mock.get(url, status=401)
    aioresponses_mock.post(OAuth.ENDPOINT, payload=token_payload("refreshed-access"))
    updated = []
    async with ClientSession() as session:
        auth = Auth(
            "qualification",
            token=current,
            token_updater=updated.append,
            http_client_session=session,
        )
        with pytest.raises(RingError, match="401"):
            await auth.async_query(url)
        assert updated[0]["access_token"] == "refreshed-access"


async def test_header_token_preserves_binary_body(
    aioresponses_mock: aioresponses,
) -> None:
    """The header-token typing boundary must preserve non-text payloads."""
    url = "https://qualification.invalid/binary"
    payload = bytes([0, 255, 128])
    aioresponses_mock.post(url, payload={"ok": True})
    async with ClientSession() as session:
        auth = Auth("qualification", token=token_payload(), http_client_session=session)
        await auth.async_query(url, method="POST", data=payload)
    request = next(iter(aioresponses_mock.requests.values()))[0]
    assert request.kwargs["data"] == payload
    assert request.kwargs["headers"]["Authorization"] == "Bearer synthetic-access"
