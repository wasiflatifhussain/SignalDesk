from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db
from app.models import User
from app.services.supabase_auth import (
    AuthConfigurationError,
    AuthTokenError,
    verify_supabase_access_token,
)
from app.services.users import get_or_create_demo_user
from app.services.users import get_or_create_external_user

bearer_scheme = HTTPBearer(auto_error=False)
logger = get_logger(__name__)


def external_user_id(provider: str, subject: str) -> str:
    return f"{provider}:{subject}"


def get_current_user(
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:
    """Current-user seam for Phase 4A.

    Supabase JWT verification will replace this implementation while keeping
    route/service ownership checks stable.
    """
    settings = get_settings()
    if credentials is None:
        if settings.auth_allow_demo_fallback:
            logger.info("Using demo auth fallback user")
            return get_or_create_demo_user(db)
        logger.warning("Authentication missing and demo fallback disabled")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is required.",
        )

    try:
        claims = verify_supabase_access_token(credentials.credentials)
    except AuthConfigurationError as exc:
        logger.error("Auth configuration error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except AuthTokenError as exc:
        logger.warning("Rejected invalid or expired auth token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    subject = str(claims["sub"])
    email = claims.get("email")
    user_metadata = claims.get("user_metadata") or {}
    display_name = user_metadata.get("name") or user_metadata.get("full_name")
    logger.debug("Authenticated external user provider=%s subject=%s", settings.auth_external_provider, subject)
    return get_or_create_external_user(
        db,
        external_id=external_user_id(settings.auth_external_provider, subject),
        email=email if isinstance(email, str) else None,
        display_name=display_name if isinstance(display_name, str) else None,
    )
