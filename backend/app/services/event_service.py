import hashlib
import secrets
import uuid
from datetime import UTC, datetime
from decimal import ROUND_CEILING, Decimal

from fastapi import HTTPException, status
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core import clock
from app.dependencies import OrganiserCredentials
from app.models import (
    Event,
    EventStatus,
    ListStatus,
    Registration,
    Reminder,
    ReminderKind,
    ReminderStatus,
    Team,
    TeamPlayer,
    Venue,
)
from app.schemas.event import EventCreate


async def _count(session: AsyncSession, event_id: uuid.UUID, list_status: ListStatus) -> int:
    stmt = select(func.count()).select_from(Registration).where(
        Registration.event_id == event_id,
        Registration.list_status == list_status,
    )
    return int(await session.scalar(stmt) or 0)


def effective_status(event: Event) -> EventStatus:
    """Return completed if the match has already finished, even if the DB still says upcoming.

    Compared in Warsaw local time — see `app.core.clock`. Using the server clock
    directly would keep finished matches marked upcoming for the length of the
    current UTC offset.
    """
    if event.status != EventStatus.UPCOMING:
        return event.status
    if clock.has_finished(event.event_date, event.event_time):
        return EventStatus.COMPLETED
    return EventStatus.UPCOMING


async def _counts_by_event(
    session: AsyncSession, event_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[ListStatus, int]]:
    """Confirmed and waitlisted totals for many matches in one query."""
    rows = await session.execute(
        select(Registration.event_id, Registration.list_status, func.count())
        .where(Registration.event_id.in_(event_ids))
        .group_by(Registration.event_id, Registration.list_status)
    )
    counts: dict[uuid.UUID, dict[ListStatus, int]] = {}
    for event_id, list_status, total in rows:
        counts.setdefault(event_id, {})[list_status] = total
    return counts


async def as_read(
    session: AsyncSession, event: Event, counts: dict[ListStatus, int] | None = None
) -> dict:
    """The API shape of a match. A list endpoint passes `counts` it already has,
    so it doesn't run two count queries per match."""
    if counts is None:
        counts = {
            list_status: await _count(session, event.id, list_status)
            for list_status in (ListStatus.CONFIRMED, ListStatus.WAITLIST)
        }
    return {
        "id": event.id,
        "venue": event.venue,
        "event_date": event.event_date,
        "event_time": event.event_time,
        "max_players": event.max_players,
        "created_by_name": event.created_by_name,
        "status": effective_status(event),
        "teams_generated": event.teams_generated,
        "confirmed_count": counts.get(ListStatus.CONFIRMED, 0),
        "waitlist_count": counts.get(ListStatus.WAITLIST, 0),
        "ai_reasoning": event.ai_reasoning,
        "ai_swap_options": event.ai_swap_options,
        "price_per_person": event.price_per_person,
        "pay_to_name": event.pay_to_name,
        "payment_method": event.payment_method,
        "payment_details": event.payment_details,
        "total_cost": event.total_cost,
        "cost_set_at": event.cost_set_at,
        "organiser_locked": event.creator_token_hash is not None,
    }


async def list_events(
    session: AsyncSession,
    status_filter: EventStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    stmt = (
        select(Event)
        .options(selectinload(Event.venue))
        .order_by(desc(Event.event_date), desc(Event.event_time))
    )
    if status_filter:
        stmt = stmt.where(Event.status == status_filter)
    stmt = stmt.limit(limit).offset(offset)
    events = (await session.scalars(stmt)).all()
    counts = await _counts_by_event(session, [event.id for event in events])
    return [await as_read(session, event, counts.get(event.id, {})) for event in events]


async def upcoming_event(session: AsyncSession) -> dict | None:
    # event_date/event_time hold Warsaw wall-clock, so the cutoff must be local
    # wall-clock too — comparing them against the server's UTC clock leaves a
    # finished match showing as the next event for hours.
    cutoff = clock.local_cutoff_for_finished()
    stmt = (
        select(Event)
        .options(selectinload(Event.venue))
        .where(
            Event.status == EventStatus.UPCOMING,
            or_(
                Event.event_date > cutoff.date(),
                and_(Event.event_date == cutoff.date(), Event.event_time > cutoff.time()),
            ),
        )
        .order_by(Event.event_date, Event.event_time)
        .limit(1)
    )
    event = await session.scalar(stmt)
    return await as_read(session, event) if event else None


async def get_event(session: AsyncSession, event_id: uuid.UUID, *, for_update: bool = False) -> Event:
    """Load an event. `for_update` locks its row until the transaction ends, so
    two requests that change the same match (joins, leaves) run one after the other."""
    stmt = select(Event).options(selectinload(Event.venue)).where(Event.id == event_id)
    if for_update:
        stmt = stmt.with_for_update(of=Event)
    event = await session.scalar(stmt)
    if not event:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found")
    return event


async def create_event(session: AsyncSession, payload: EventCreate) -> dict:
    venue = await session.get(Venue, payload.venue_id)
    if not venue:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venue not found")
    creator_token = secrets.token_urlsafe(32)
    event = Event(**payload.model_dump(), creator_token_hash=_hash_token(creator_token))
    session.add(event)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have an event on that date") from exc
    event.venue = venue
    return {**await as_read(session, event), "creator_token": creator_token}


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def assert_organiser(event: Event, creator_name: str, creds: OrganiserCredentials, action: str) -> None:
    """Refuse unless the caller runs this match.

    Accepted proof, in order: the admin key (an admin can step in for an
    organiser who changed phones), or the match's organiser token. Matches
    created before tokens existed have no hash and fall back to the organiser's
    name, the old rule, until they are over.
    """
    if creds.is_admin:
        return
    if event.creator_token_hash is not None:
        if creds.event_token and secrets.compare_digest(
            _hash_token(creds.event_token), event.creator_token_hash
        ):
            return
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Only the organiser can {action}, from the phone they created the match on.",
        )
    if not is_creator(event, creator_name):
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Only the event creator can {action}")


def is_creator(event: Event, name: str) -> bool:
    """Whether `name` is the organiser of `event`.

    Matched case-insensitively and on first name alone, because the session name
    is free text with no auth (the same rule the Remind button uses).
    """
    claimed = name.strip().casefold()
    stored = event.created_by_name.strip().casefold()
    return bool(claimed) and (claimed == stored or claimed == stored.split()[0])


def split_cost(total_cost: Decimal, players: int) -> Decimal:
    """Each player's share of `total_cost`, rounded up to the next grosz.

    Rounding up means the group never collects less than the bill: 1000 zł over
    13 players is 76.93 each (1000.09 in total), not 76.92 (999.96).
    """
    return (Decimal(total_cost) / players).quantize(Decimal("0.01"), rounding=ROUND_CEILING)


async def _payment_requests_sent(session: AsyncSession, event_id: uuid.UUID) -> bool:
    stmt = select(func.count()).select_from(Reminder).where(
        Reminder.event_id == event_id,
        Reminder.kind == ReminderKind.PAYMENT,
        Reminder.status == ReminderStatus.SENT,
    )
    return bool(await session.scalar(stmt))


async def set_total_cost(
    session: AsyncSession,
    event_id: uuid.UUID,
    creator_name: str,
    total_cost: Decimal,
    creds: OrganiserCredentials,
) -> dict:
    """Record what the pitch actually cost and derive the per-person price.

    Used for matches priced after full time (Fame Sport, where Multisport cards
    change the bill every week). The split is over the confirmed players, so it is
    only allowed once the match is over and the list can no longer change. The
    WhatsApp payment request is scheduled from `cost_set_at`.
    """
    event = await get_event(session, event_id)
    assert_organiser(event, creator_name, creds, "set the amount")

    current = effective_status(event)
    if current == EventStatus.CANCELLED:
        raise HTTPException(status.HTTP_409_CONFLICT, "A cancelled match has no cost")
    if current != EventStatus.COMPLETED:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Set the amount after the match, so it is split over everyone who played",
        )
    if event.total_cost is None and event.price_per_person is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This match has a fixed price per person")

    players = await _count(session, event.id, ListStatus.CONFIRMED)
    if players == 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nobody played, so there is nothing to split")
    if await _payment_requests_sent(session, event.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Payment requests have already gone out, so the amount can't change"
        )

    event.total_cost = total_cost
    event.price_per_person = split_cost(total_cost, players)
    event.cost_set_at = datetime.now(UTC)
    await session.commit()
    return await as_read(session, event)


async def cancel_event(
    session: AsyncSession, event_id: uuid.UUID, creator_name: str, creds: OrganiserCredentials
) -> dict:
    event = await get_event(session, event_id)
    assert_organiser(event, creator_name, creds, "cancel it")
    event.status = EventStatus.CANCELLED
    await session.commit()
    return await as_read(session, event)


async def delete_event(
    session: AsyncSession, event_id: uuid.UUID, creator_name: str, creds: OrganiserCredentials
) -> None:
    event = await get_event(session, event_id)
    assert_organiser(event, creator_name, creds, "delete it")
    if event.status != EventStatus.CANCELLED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only cancelled events can be deleted")
    # Delete children explicitly — no DB-level CASCADE on these FKs
    team_ids = (await session.scalars(select(Team.id).where(Team.event_id == event_id))).all()
    if team_ids:
        await session.execute(TeamPlayer.__table__.delete().where(TeamPlayer.team_id.in_(team_ids)))
    await session.execute(Team.__table__.delete().where(Team.event_id == event_id))
    await session.execute(Registration.__table__.delete().where(Registration.event_id == event_id))
    await session.delete(event)
    await session.commit()
