"""Shared FastAPI dependencies: the request-scoped DB session and the
secret-based guards.

This app has no user accounts: identity is a name in localStorage. Anything that
must not be callable by whoever types the right name is protected by a secret
instead:

- `X-Internal-Secret` (`internal_api_secret`): the scheduler tick and the
  operator `/admin` router.
- `X-Admin-Key` (`admin_access_key`): the squad admins' portal and card edits.
- `X-Event-Token`: the per-event organiser token handed to the browser that
  created the match (see `event_service.assert_organiser`).

Every guard fails closed: an unconfigured secret refuses requests rather than
letting them through.
"""

import secrets
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session

SessionDep = Annotated[AsyncSession, Depends(get_session)]

INTERNAL_SECRET_HEADER = "X-Internal-Secret"
ADMIN_KEY_HEADER = "X-Admin-Key"
EVENT_TOKEN_HEADER = "X-Event-Token"


def secrets_match(presented: str | None, configured: str | None) -> bool:
    """Constant-time comparison that is false whenever either side is missing."""
    if not presented or not configured:
        return False
    return secrets.compare_digest(presented.encode(), configured.encode())


def _require_secret(configured: str | None, presented: str | None, what: str) -> None:
    if not configured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"{what} is not configured on this server.")
    if not presented:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"{what} required.")
    if not secrets_match(presented, configured):
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Invalid {what[0].lower()}{what[1:]}.")


async def require_internal_secret(
    x_internal_secret: Annotated[str | None, Header(alias=INTERNAL_SECRET_HEADER)] = None,
) -> None:
    """Reject the request unless it carries the configured shared secret."""
    _require_secret(get_settings().internal_api_secret, x_internal_secret, "Internal secret")


async def require_admin_key(
    x_admin_key: Annotated[str | None, Header(alias=ADMIN_KEY_HEADER)] = None,
) -> None:
    """Reject the request unless it carries the squad admins' key."""
    _require_secret(get_settings().admin_access_key, x_admin_key, "Admin key")


async def has_admin_key(
    x_admin_key: Annotated[str | None, Header(alias=ADMIN_KEY_HEADER)] = None,
) -> bool:
    """Whether the request carries a valid admin key, for routes where the key
    widens what a caller may do but isn't required."""
    return secrets_match(x_admin_key, get_settings().admin_access_key)


@dataclass(frozen=True)
class OrganiserCredentials:
    """What a caller presented to prove they run a match."""

    event_token: str | None
    is_admin: bool


async def organiser_credentials(
    is_admin: Annotated[bool, Depends(has_admin_key)],
    x_event_token: Annotated[str | None, Header(alias=EVENT_TOKEN_HEADER)] = None,
) -> OrganiserCredentials:
    return OrganiserCredentials(event_token=x_event_token, is_admin=is_admin)


InternalSecretDep = Annotated[None, Depends(require_internal_secret)]
AdminKeyDep = Annotated[None, Depends(require_admin_key)]
HasAdminKeyDep = Annotated[bool, Depends(has_admin_key)]
OrganiserDep = Annotated[OrganiserCredentials, Depends(organiser_credentials)]
