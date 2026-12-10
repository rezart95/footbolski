import uuid

from fastapi import APIRouter, Query, Response, status

from app.dependencies import AdminKeyDep, HasAdminKeyDep, SessionDep
from app.schemas.history import HistoryItem
from app.schemas.player import (
    PlayerContactDetail,
    PlayerCreate,
    PlayerDelete,
    PlayerNotesUpdate,
    PlayerPhoneUpdateByName,
    PlayerRead,
    PlayerUpdate,
)
from app.services import history_service, player_service

router = APIRouter(prefix="/players", tags=["players"])


@router.get("", response_model=list[PlayerRead])
async def list_players(session: SessionDep):
    return await player_service.list_players(session)


@router.get("/admin/contact", response_model=list[PlayerContactDetail])
async def list_contact_detail(
    session: SessionDep, _guard: AdminKeyDep, requested_by: str = Query(min_length=1, max_length=255)
):
    """Admin-portal view of every player's phone number and scouting notes.
    Needs the admin key; the name only picks which admin is asking."""
    return await player_service.list_contact_detail_for_admin(session, requested_by)


@router.post("", response_model=PlayerRead, status_code=201)
async def create_player(payload: PlayerCreate, session: SessionDep, admin_verified: HasAdminKeyDep):
    """Anyone may create the card for their own name; creating someone else's
    needs the admin key (see `player_service._assert_can_create`)."""
    return await player_service.create_player(session, payload, admin_verified=admin_verified)


@router.get("/history", response_model=list[HistoryItem])
async def player_history(session: SessionDep, name: str = Query(min_length=1, max_length=255)):
    """Every match `name` signed up for, newest first, with their place and
    payment. Declared before `/{player_id}` so "history" isn't parsed as an id."""
    return await history_service.history_for(session, name)


@router.get("/{player_id}", response_model=PlayerRead)
async def get_player(player_id: uuid.UUID, session: SessionDep):
    return await player_service.get_player(session, player_id)


@router.put("/{player_id}", response_model=PlayerRead)
async def update_player(player_id: uuid.UUID, payload: PlayerUpdate, session: SessionDep, _guard: AdminKeyDep):
    return await player_service.update_player(session, player_id, payload)


@router.patch("/{player_id}/notes", response_model=PlayerContactDetail)
async def update_player_notes(
    player_id: uuid.UUID, payload: PlayerNotesUpdate, session: SessionDep, _guard: AdminKeyDep
):
    return await player_service.set_player_notes(session, player_id, payload.notes, payload.requested_by)


@router.patch("/{player_id}/phone", response_model=PlayerContactDetail)
async def update_player_phone(
    player_id: uuid.UUID, payload: PlayerPhoneUpdateByName, session: SessionDep, _guard: AdminKeyDep
):
    """Admin-portal phone write — same session-name gate as notes and deletion."""
    return await player_service.set_player_phone_for_admin(
        session, player_id, payload.phone_number, payload.requested_by
    )


@router.delete("/{player_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_player(
    player_id: uuid.UUID, payload: PlayerDelete, session: SessionDep, _guard: AdminKeyDep
) -> Response:
    await player_service.delete_player(session, player_id, payload.requested_by)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/relink-registrations", response_model=dict)
async def relink_registrations(session: SessionDep, _guard: AdminKeyDep):
    """Back-fill player_id on all registrations where display_name matches a known player."""
    count = await player_service.relink_all_registrations(session)
    return {"linked": count}
