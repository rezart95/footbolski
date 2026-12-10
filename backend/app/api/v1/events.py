import uuid

from fastapi import APIRouter, Query, Response

from app.dependencies import OrganiserDep, SessionDep
from app.models import EventStatus
from app.schemas.event import CreatorAction, EventCostUpdate, EventCreate, EventCreated, EventRead
from app.services import calendar_service, event_service

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=list[EventRead])
async def list_events(
    session: SessionDep,
    status: EventStatus | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    return await event_service.list_events(session, status, limit, offset)


@router.get("/upcoming", response_model=EventRead | None)
async def upcoming_event(session: SessionDep) -> dict | None:
    return await event_service.upcoming_event(session)


@router.post("", response_model=EventCreated, status_code=201)
async def create_event(payload: EventCreate, session: SessionDep) -> dict:
    return await event_service.create_event(session, payload)


@router.get("/{event_id}", response_model=EventRead)
async def get_event(event_id: uuid.UUID, session: SessionDep) -> dict:
    event = await event_service.get_event(session, event_id)
    return await event_service.as_read(session, event)


@router.get("/{event_id}/calendar.ics")
async def event_calendar(event_id: uuid.UUID, session: SessionDep) -> Response:
    event = await event_service.get_event(session, event_id)
    return Response(
        content=calendar_service.build_event_ics(event),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'inline; filename="footbolski-{event.event_date}.ics"'},
    )


@router.patch("/{event_id}/cost", response_model=EventRead)
async def set_event_cost(
    event_id: uuid.UUID, payload: EventCostUpdate, session: SessionDep, creds: OrganiserDep
) -> dict:
    """Enter what the pitch cost after the match; the per-person price is derived."""
    return await event_service.set_total_cost(
        session, event_id, payload.created_by_name, payload.total_cost, creds
    )


@router.patch("/{event_id}/cancel", response_model=EventRead)
async def cancel_event(
    event_id: uuid.UUID, payload: CreatorAction, session: SessionDep, creds: OrganiserDep
) -> dict:
    return await event_service.cancel_event(session, event_id, payload.created_by_name, creds)


@router.delete("/{event_id}", status_code=204)
async def delete_event(
    event_id: uuid.UUID, payload: CreatorAction, session: SessionDep, creds: OrganiserDep
) -> None:
    await event_service.delete_event(session, event_id, payload.created_by_name, creds)
