"""The list rules, against a real database: capacity under concurrent joins and the
closed list after full time."""

import asyncio
import uuid
from datetime import date, time

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Event, ListStatus, Registration, Venue
from app.services import registration_service

pytestmark = pytest.mark.usefixtures("database")


async def _make_event(max_players: int, event_date: date) -> uuid.UUID:
    async with SessionLocal() as session:
        venue = Venue(name=f"Test pitch {uuid.uuid4()}", players_per_side=7, max_players=14)
        session.add(venue)
        await session.flush()
        event = Event(
            venue_id=venue.id, event_date=event_date, event_time=time(19, 30),
            max_players=max_players, created_by_name="Org Aniser",
        )
        session.add(event)
        await session.commit()
        return event.id


async def _join(event_id: uuid.UUID, name: str) -> Registration:
    async with SessionLocal() as session:
        return await registration_service.register(session, event_id, name)


async def _list(event_id: uuid.UUID) -> list[Registration]:
    async with SessionLocal() as session:
        rows = await session.scalars(select(Registration).where(Registration.event_id == event_id))
        return list(rows)


async def test_simultaneous_joins_for_the_last_spot_give_one_confirmed_player():
    event_id = await _make_event(max_players=3, event_date=date(2099, 1, 1))
    await _join(event_id, "First")
    await _join(event_id, "Second")  # 2 of 3 spots taken, one left

    await asyncio.gather(*(_join(event_id, f"Racer {i}") for i in range(6)))

    rows = await _list(event_id)
    confirmed = sorted(r.position for r in rows if r.list_status == ListStatus.CONFIRMED)
    waitlist = sorted(r.position for r in rows if r.list_status == ListStatus.WAITLIST)
    assert confirmed == [1, 2, 3]
    assert waitlist == [1, 2, 3, 4, 5]


async def test_the_list_is_closed_after_full_time():
    event_id = await _make_event(max_players=14, event_date=date(2020, 1, 1))
    with pytest.raises(HTTPException) as late_join:
        await _join(event_id, "Latecomer")
    assert late_join.value.status_code == 409

    # A registration that already exists cannot be withdrawn after the match either.
    async with SessionLocal() as session:
        reg = Registration(
            event_id=event_id, display_name="Played", list_status=ListStatus.CONFIRMED, position=1
        )
        session.add(reg)
        await session.commit()
        reg_id = reg.id
    async with SessionLocal() as session:
        with pytest.raises(HTTPException) as late_leave:
            await registration_service.unregister(session, event_id, reg_id, "Played")
        assert late_leave.value.status_code == 409


async def test_event_list_reports_the_same_counts_as_a_single_event():
    from app.services import event_service

    event_id = await _make_event(max_players=2, event_date=date(2099, 2, 1))
    for name in ("One", "Two", "Three"):
        await _join(event_id, name)  # two confirmed, one waitlisted

    async with SessionLocal() as session:
        listed = next(e for e in await event_service.list_events(session, limit=100) if e["id"] == event_id)
        single = await event_service.as_read(session, await event_service.get_event(session, event_id))
    assert (listed["confirmed_count"], listed["waitlist_count"]) == (2, 1)
    assert (single["confirmed_count"], single["waitlist_count"]) == (2, 1)
