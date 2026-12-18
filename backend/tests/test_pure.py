"""Rules that need no database: money, balance, who may act as organiser, uploads."""

import hashlib
from datetime import date, time
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.dependencies import OrganiserCredentials
from app.models import Event
from app.services.event_service import assert_organiser, split_cost
from app.services.storage_service import detect_image
from app.services.team_solver import SolverPlayer, solve


def test_split_cost_rounds_up_so_the_group_never_collects_less():
    assert split_cost(Decimal("1000"), 13) == Decimal("76.93")  # 76.92 would collect 999.96
    assert split_cost(Decimal("295"), 12) == Decimal("24.59")
    assert split_cost(Decimal("300"), 12) == Decimal("25.00")  # exact stays exact


def test_solver_puts_the_two_strongest_players_on_different_sides():
    players = [SolverPlayer("Star One", 9.0, "ATT"), SolverPlayer("Star Two", 9.0, "MID")] + [
        SolverPlayer(f"Player {i}", 5.0, "DEF" if i % 2 else "MID") for i in range(12)
    ]
    split = solve(players)
    side_of = {p.name: "a" for p in split.team_a} | {p.name: "b" for p in split.team_b}
    assert side_of["Star One"] != side_of["Star Two"]
    assert split.strength_gap == 0
    assert len(split.team_a) == len(split.team_b) == 7


def _event(token: str | None = "secret-token") -> Event:
    return Event(
        created_by_name="Org Aniser",
        event_date=date(2099, 1, 1),
        event_time=time(19, 30),
        creator_token_hash=hashlib.sha256(token.encode()).hexdigest() if token else None,
    )


def _creds(token: str | None = None, admin: bool = False) -> OrganiserCredentials:
    return OrganiserCredentials(event_token=token, is_admin=admin)


def test_organiser_token_is_required_once_a_match_has_one():
    event = _event()
    assert_organiser(event, "x", _creds("secret-token"), "cancel it")  # right token passes
    assert_organiser(event, "x", _creds(admin=True), "cancel it")  # admin key passes
    for creds in (_creds(), _creds("wrong")):
        with pytest.raises(HTTPException) as refused:
            assert_organiser(event, "Org Aniser", creds, "cancel it")  # the right name is not enough
        assert refused.value.status_code == 403


def test_old_matches_without_a_token_still_use_the_name_check():
    event = _event(token=None)
    assert_organiser(event, "org aniser", _creds(), "cancel it")
    assert_organiser(event, "Org", _creds(), "cancel it")
    with pytest.raises(HTTPException):
        assert_organiser(event, "Mallory", _creds(), "cancel it")


def test_uploads_are_identified_by_content_not_by_name():
    assert detect_image(b"\xff\xd8\xff\xe0data") == (".jpg", "image/jpeg")
    assert detect_image(b"\x89PNG\r\n\x1a\nrest") == (".png", "image/png")
    assert detect_image(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == (".webp", "image/webp")
    assert detect_image(b"<html><script>alert(1)</script></html>") is None
