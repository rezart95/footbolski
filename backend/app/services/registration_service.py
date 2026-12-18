import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EventStatus, ListStatus, Player, Registration
from app.dependencies import OrganiserCredentials
from app.services import event_service, promotion_notice
from app.services.event_service import get_event


async def list_registrations(session: AsyncSession, event_id: uuid.UUID) -> list[Registration]:
    stmt = (
        select(Registration)
        .where(Registration.event_id == event_id)
        .order_by(Registration.list_status, Registration.position)
    )
    return list((await session.scalars(stmt)).all())


async def _next_position(session: AsyncSession, event_id: uuid.UUID, status_: ListStatus) -> int:
    stmt = select(func.count()).select_from(Registration).where(
        Registration.event_id == event_id,
        Registration.list_status == status_,
    )
    return int(await session.scalar(stmt) or 0) + 1


async def _matching_player(session: AsyncSession, name: str) -> Player | None:
    # Exact match first
    stmt = select(Player).where(func.lower(Player.name) == name.casefold()).limit(1)
    player = await session.scalar(stmt)
    if player:
        return player
    # Fall back to first-word match (e.g. "Jan Kowalski" -> "Jan")
    first = name.split()[0].casefold()
    if first != name.casefold():
        stmt = select(Player).where(func.lower(Player.name) == first).limit(1)
        player = await session.scalar(stmt)
    return player


def _assert_open(event) -> None:
    """The list only changes while the match is still to come. After full time it
    feeds the cost split and the payment requests, so joining or leaving then
    would charge someone for a game they did not play."""
    current = event_service.effective_status(event)
    if current == EventStatus.CANCELLED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cannot register to a cancelled event")
    if current != EventStatus.UPCOMING:
        raise HTTPException(status.HTTP_409_CONFLICT, "This match is over, so the list is closed")


async def register(session: AsyncSession, event_id: uuid.UUID, name: str) -> Registration:
    # Lock the match first: without it, two people tapping "join" for the last
    # spot both count 13 of 14 and both get confirmed.
    event = await get_event(session, event_id, for_update=True)
    _assert_open(event)
    registrations = await list_registrations(session, event_id)
    if any(item.display_name.casefold() == name.casefold() for item in registrations):
        raise HTTPException(status.HTTP_409_CONFLICT, "This name is already registered")
    confirmed = sum(1 for item in registrations if item.list_status == ListStatus.CONFIRMED)
    list_status = ListStatus.CONFIRMED if confirmed < event.max_players else ListStatus.WAITLIST
    player = await _matching_player(session, name)
    registration = Registration(
        event_id=event_id,
        player_id=player.id if player else None,
        display_name=name,
        list_status=list_status,
        position=await _next_position(session, event_id, list_status),
    )
    session.add(registration)
    await session.commit()
    await session.refresh(registration)
    return registration


async def _resequence(session: AsyncSession, event_id: uuid.UUID) -> None:
    for status_ in (ListStatus.CONFIRMED, ListStatus.WAITLIST):
        items = [item for item in await list_registrations(session, event_id) if item.list_status == status_]
        for index, item in enumerate(items, start=1):
            item.position = index


async def unregister(session: AsyncSession, event_id: uuid.UUID, registration_id: uuid.UUID, name: str) -> None:
    event = await get_event(session, event_id, for_update=True)
    if event_service.effective_status(event) == EventStatus.COMPLETED:
        raise HTTPException(status.HTTP_409_CONFLICT, "This match is over, so the list is closed")
    registration = await session.get(Registration, registration_id)
    if not registration or registration.event_id != event_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Registration not found")
    if registration.display_name.casefold() != name.casefold():
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Name does not match registration")
    was_confirmed = registration.list_status == ListStatus.CONFIRMED
    leaver_name = registration.display_name
    await session.delete(registration)
    await session.flush()
    # Capture promoted player details before commit expires the ORM attributes.
    promoted_player_id: uuid.UUID | None = None
    promoted_name: str | None = None
    if was_confirmed:
        waitlist = [item for item in await list_registrations(session, event_id) if item.list_status == ListStatus.WAITLIST]
        if waitlist:
            waitlist[0].list_status = ListStatus.CONFIRMED
            promoted_player_id = waitlist[0].player_id
            promoted_name = waitlist[0].display_name
    await _resequence(session, event_id)
    await session.commit()

    # Tell the auto-promoted waitlist player they now have a confirmed spot.
    # Exempt from the per-event message budget: a silently promoted player who
    # does not turn up is the exact failure the ladder exists to prevent.
    if promoted_player_id and (promoted_name or "").casefold() != leaver_name.casefold():
        event = await get_event(session, event_id)
        await promotion_notice.notify_promoted(
            session,
            player_id=promoted_player_id,
            event=event,
            venue_name=event.venue.name,
        )


async def set_payment(session: AsyncSession, registration_id: uuid.UUID, paid: bool) -> Registration:
    registration = await session.get(Registration, registration_id)
    if not registration:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Registration not found")
    registration.has_paid = paid
    registration.paid_at = datetime.now(UTC) if paid else None
    await session.commit()
    await session.refresh(registration)
    return registration


async def update_guest_profile(
    session: AsyncSession,
    event_id: uuid.UUID,
    registration_id: uuid.UUID,
    guest_profile,  # GuestProfile | None — avoid circular import; validated upstream
    creator_name: str,
    creds: OrganiserCredentials,
) -> Registration:
    """Rate a guest for the team split. Organiser-only: the profile feeds the
    split the organiser runs."""
    registration = await session.get(Registration, registration_id)
    if not registration or registration.event_id != event_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Registration not found")
    event_service.assert_organiser(
        await event_service.get_event(session, event_id), creator_name, creds, "rate guests"
    )
    if registration.player_id is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This player is already linked to a profile — edit their profile instead.",
        )
    registration.guest_profile = guest_profile.model_dump(exclude_none=True) if guest_profile else None
    await session.commit()
    await session.refresh(registration)
    return registration
