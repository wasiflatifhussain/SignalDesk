from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import User


def get_or_create_demo_user(db: Session) -> User:
    """Return the opt-in local demo user for smoke testing without Supabase auth."""
    settings = get_settings()
    user = db.scalar(select(User).where(User.external_id == settings.demo_user_external_id))
    if user is None:
        user = User(
            external_id=settings.demo_user_external_id,
            email=settings.demo_user_email,
            display_name=settings.demo_user_display_name,
            is_demo=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def get_or_create_external_user(
    db: Session,
    external_id: str,
    email: str | None,
    display_name: str | None = None,
) -> User:
    user = db.scalar(select(User).where(User.external_id == external_id))
    if user is None:
        user = User(
            external_id=external_id,
            email=email,
            display_name=display_name or email or "SignalDesk User",
            is_demo=False,
        )
        db.add(user)
    else:
        if email and user.email != email:
            user.email = email
        if display_name and user.display_name != display_name:
            user.display_name = display_name
    db.commit()
    db.refresh(user)
    return user
