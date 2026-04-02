import logging
import time
from collections.abc import Mapping

import httpx
from fastapi import HTTPException, Request, status
from jose import JWTError, jwt

from app.core.config import get_settings
from app.core.security import decode_access_token

logger = logging.getLogger(__name__)
settings = get_settings()

_jwks_cache: dict[str, object] = {"keys": {}, "expires_at": 0.0}


class AuthResolutionResult(dict):
    @property
    def provider(self) -> str:
        return str(self["provider"])

    @property
    def subject(self) -> str:
        return str(self["subject"])

    @property
    def user_id(self) -> int:
        return int(self["user_id"])


def _extract_bearer_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    return None


async def _load_jwks() -> Mapping[str, object]:
    now = time.time()
    if _jwks_cache["keys"] and float(_jwks_cache["expires_at"]) > now:
        return _jwks_cache["keys"]  # type: ignore[return-value]

    jwks_url = settings.resolved_entra_jwks_url
    if not jwks_url:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ENTRA_JWKS_URL or ENTRA_TENANT_ID must be configured",
        )

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(jwks_url)
        response.raise_for_status()
        data = response.json()

    _jwks_cache["keys"] = data
    _jwks_cache["expires_at"] = now + 3600
    return data


async def _validate_entra_bearer(token: str) -> dict:
    try:
        header = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token header") from exc

    kid = header.get("kid")
    if not kid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token key id")

    jwks = await _load_jwks()
    keys = jwks.get("keys", [])

    rsa_key = None
    for key in keys:
        if key.get("kid") == kid:
            rsa_key = {
                "kty": key.get("kty"),
                "kid": key.get("kid"),
                "use": key.get("use"),
                "n": key.get("n"),
                "e": key.get("e"),
            }
            break

    if rsa_key is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Signing key not found")

    issuer = settings.resolved_entra_issuer
    audience = settings.entra_audience.strip() or settings.entra_client_id.strip()

    if not issuer or not audience:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ENTRA_ISSUER/ENTRA_TENANT_ID and ENTRA_AUDIENCE/ENTRA_CLIENT_ID are required",
        )

    try:
        claims = jwt.decode(
            token,
            rsa_key,
            algorithms=["RS256"],
            issuer=issuer,
            audience=audience,
        )
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Entra token") from exc

    return claims


async def resolve_auth_context(request: Request) -> AuthResolutionResult:
    provider = settings.auth_provider_normalized

    if provider == "api_key":
        presented_key = request.headers.get(settings.static_api_key_header)
        if not presented_key or presented_key != settings.static_api_key_value:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
        return AuthResolutionResult(
            provider="api_key",
            subject="static_api_key",
            user_id=settings.auth_fallback_user_id,
        )

    if provider == "entra":
        token = _extract_bearer_token(request)
        if not token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
        claims = await _validate_entra_bearer(token)
        subject = str(claims.get("oid") or claims.get("sub") or "")
        if not subject:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Entra subject")
        return AuthResolutionResult(
            provider="entra",
            subject=subject,
            user_id=settings.auth_fallback_user_id,
        )

    if provider == "custom_jwt":
        token = _extract_bearer_token(request)
        if not token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
        subject = decode_access_token(token)
        if subject is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        try:
            user_id = int(subject)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject") from exc
        return AuthResolutionResult(
            provider="custom_jwt",
            subject=subject,
            user_id=user_id,
        )

    logger.error("auth_provider.unsupported", extra={"provider": provider})
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Unsupported auth provider. Use custom_jwt, api_key, or entra.",
    )
