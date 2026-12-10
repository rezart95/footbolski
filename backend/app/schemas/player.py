"""Pydantic schemas for player cards.

`PlayerRead` is returned by the public `GET /api/v1/players`, which anyone can
call, so it carries neither `phone_number` nor the scouting `notes`. Both live
only in `PlayerContactDetail`, served by admin-key-gated routes.
`PlayerContactStatus` (no digits) remains for the internal-secret `/admin`
router used by server-side callers.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import PlayerPosition


class PlayerFields(BaseModel):
    """The public part of a card."""

    name: str = Field(min_length=1, max_length=255)
    photo_url: str | None = None
    skill_rating: int = Field(default=5, ge=1, le=10)
    primary_position: PlayerPosition = PlayerPosition.MID

    # Physical profile
    age: int | None = Field(default=None, ge=10, le=80)
    height_cm: int | None = Field(default=None, ge=140, le=220)
    build: str | None = Field(default=None, max_length=50)
    preferred_role: str | None = Field(default=None, max_length=100)

    # Attribute ratings 1–10
    speed: int | None = Field(default=None, ge=1, le=10)
    technique: int | None = Field(default=None, ge=1, le=10)
    passing: int | None = Field(default=None, ge=1, le=10)
    defending: int | None = Field(default=None, ge=1, le=10)
    shooting: int | None = Field(default=None, ge=1, le=10)
    aerial: int | None = Field(default=None, ge=1, le=10)
    stamina: int | None = Field(default=None, ge=1, le=10)
    work_rate: int | None = Field(default=None, ge=1, le=10)


class PlayerBase(PlayerFields):
    """What a card is written with: the public fields plus the private notes."""

    notes: str | None = Field(default=None, max_length=500)


class PlayerCreate(PlayerBase):
    requested_by: str = Field(min_length=1, max_length=255)


class PlayerUpdate(PlayerBase):
    """Fields a player may change on their own card.

    Applied with `exclude_unset=True`, so a payload that omits a field leaves the
    stored value alone rather than resetting it to this schema's default.
    """

    requested_by: str = Field(min_length=1, max_length=255)


class PlayerPhoneUpdate(BaseModel):
    """Admin-only phone write. Never part of PlayerBase — see the module docstring."""

    phone_number: str | None = Field(default=None, max_length=32)


class PlayerPhoneUpdateByName(PlayerPhoneUpdate):
    """Same write, reachable from the admin portal (admin-key gated) rather
    than the internal-secret `/admin` router. `requested_by` must also be one of
    `player_service.ADMIN_NAMES`."""

    requested_by: str = Field(min_length=1, max_length=255)


class PlayerContactStatus(BaseModel):
    """A player's reachability and ladder tier, with no digits in it. Used by
    the secret-gated `/admin` router — see `PlayerContactDetail` for the
    admin-portal counterpart that does carry the number."""

    id: uuid.UUID
    name: str
    has_phone: bool
    tier: str


class PlayerContactDetail(BaseModel):
    """Admin-portal view of a player's private data: the phone number digits
    and the scouting notes. Only ever returned by admin-key-gated routes."""

    id: uuid.UUID
    name: str
    phone_number: str | None
    tier: str
    notes: str | None = None


class PlayerTierUpdate(BaseModel):
    """Admin-only tier write. Same confidentiality rule as phone_number: `tier`
    is never part of PlayerBase, so it can never reach a player-facing response —
    a visible core/rest label in a friend group is a social hazard with no
    product upside (see DESIGN.md)."""

    tier: Literal["core", "rest"]


class PlayerNotesUpdate(BaseModel):
    """Admin-portal scouting-notes write. `requested_by` is the free-text
    session name, checked against `player_service.ADMIN_NAMES`."""

    notes: str | None = Field(default=None, max_length=500)
    requested_by: str = Field(min_length=1, max_length=255)


class PlayerDelete(BaseModel):
    """Admin-portal card deletion. `requested_by` is the free-text session name,
    checked against `player_service.ADMIN_NAMES`."""

    requested_by: str = Field(min_length=1, max_length=255)


class PlayerRead(PlayerFields):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)