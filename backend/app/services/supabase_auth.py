from functools import lru_cache
from typing import Any

import jwt
from jwt import PyJWKClient, PyJWTError

from app.core.config import get_settings


class AuthConfigurationError(RuntimeError):
    pass


class AuthTokenError(RuntimeError):
    pass


@lru_cache
def _jwks_client() -> PyJWKClient:
    settings = get_settings()
    if not settings.supabase_project_url:
        raise AuthConfigurationError("Supabase project URL is not configured.")

    project_url = settings.supabase_project_url.rstrip("/")
    return PyJWKClient(f"{project_url}/auth/v1/.well-known/jwks.json")


def verify_supabase_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    if not settings.supabase_project_url or not settings.supabase_jwt_issuer:
        raise AuthConfigurationError("Supabase JWT verification is not configured.")

    try:
        signing_key = _jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=settings.supabase_jwt_audience,
            issuer=settings.supabase_jwt_issuer,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
    except PyJWTError as exc:
        raise AuthTokenError("Invalid Supabase access token.") from exc

    return claims
