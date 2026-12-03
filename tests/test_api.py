from datetime import timedelta

import pytest

from playzone.extensions import db
from playzone.models import GameSession, QuizQuestion, utcnow


def start(client, game, **extra):
    response = client.post("/api/v1/sessions", json={"game": game, **extra})
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def test_register_login_logout(client):
    bad = client.post(
        "/api/v1/auth/register",
        json={"email": "nope", "username": "a", "password": "short"},
    )
    assert bad.status_code == 400
    assert set(bad.get_json()["error"]["fields"]) == {"email", "username", "password"}

    ok = client.post(
        "/api/v1/auth/register",
        json={"email": "player@example.com", "username": "player", "password": "Password123"},
    )
    assert ok.status_code == 201
    assert ok.get_json()["state"]["user"]["username"] == "player"

    duplicate = client.post(
        "/api/v1/auth/register",
        json={"email": "player@example.com", "username": "other", "password": "Password123"},
    )
    assert duplicate.status_code == 409

    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/me").status_code == 401

    wrong = client.post("/api/v1/auth/login", json={"email": "player@example.com", "password": "bad"})
    assert wrong.status_code == 401

    login = client.post("/api/v1/auth/login", json={"email": "player@example.com", "password": "Password123"})
    assert login.status_code == 200
    assert client.get("/api/v1/me").get_json()["state"]["stats"]["points"] == 0


def test_quiz_session_scored_server_side(client, user):
    payload = start(client, "quiz", difficulty=1)["payload"]
    assert len(payload["questions"]) == 8
    assert "answer" not in payload["questions"][0]

    session = GameSession.query.order_by(GameSession.id.desc()).first()
    session.started_at = utcnow() - timedelta(seconds=30)
    db.session.commit()

    for question in payload["questions"]:
        row = db.session.get(QuizQuestion, question["id"])
        response = client.post(
            f"/api/v1/sessions/{session.uuid}/event", json={"choice": row.answer}
        )
        assert response.status_code == 200, response.get_json()
        assert response.get_json()["result"]["correct"] is True

    finish = client.post(f"/api/v1/sessions/{session.uuid}/finish", json={})
    assert finish.status_code == 200, finish.get_json()
    body = finish.get_json()
    assert body["result"] == "win"
    assert body["score"] > 0
    assert body["state"]["stats"]["points"] >= body["score"]
    assert body["state"]["user"]["level"] >= 1

    # A session can only be finished once.
    again = client.post(f"/api/v1/sessions/{session.uuid}/finish", json={})
    assert again.status_code == 400


def test_word_session(client, user):
    payload = start(client, "word", category="animals")["payload"]
    session = GameSession.query.order_by(GameSession.id.desc()).first()
    word = session.state["word"].upper()
    for letter in sorted(set(word)):
        response = client.post(f"/api/v1/sessions/{session.uuid}/event", json={"letter": letter})
        assert response.status_code == 200, response.get_json()
    finish = client.post(f"/api/v1/sessions/{session.uuid}/finish", json={})
    assert finish.status_code == 200
    assert finish.get_json()["result"] == "win"


def test_memory_session(client, user):
    payload = start(client, "memory", difficulty=1)["payload"]
    assert "cards" not in payload  # the deck must never be sent to the client
    assert payload["count"] == payload["cols"] * payload["rows"]
    session = GameSession.query.order_by(GameSession.id.desc()).first()
    cards = session.state["deck"]
    seen = {}
    order = []
    for index, value in enumerate(cards):
        if value in seen:
            order.append((seen.pop(value), index))
        else:
            seen[value] = index
    for a, b in order:
        assert client.post(f"/api/v1/sessions/{session.uuid}/event", json={"index": a}).status_code == 200
        assert client.post(f"/api/v1/sessions/{session.uuid}/event", json={"index": b}).status_code == 200
    finish = client.post(f"/api/v1/sessions/{session.uuid}/finish", json={})
    assert finish.status_code == 200, finish.get_json()
    assert finish.get_json()["result"] == "win"


def test_chess_session_and_ai(client, user):
    payload = start(client, "chess", mode="cpu", difficulty=1)["payload"]
    assert payload["fen"].startswith("rnbqkbnr")
    session = GameSession.query.order_by(GameSession.id.desc()).first()

    illegal = client.post(
        f"/api/v1/sessions/{session.uuid}/event", json={"from": "e2", "to": "e5"}
    )
    assert illegal.status_code == 400

    move = client.post(
        f"/api/v1/sessions/{session.uuid}/event", json={"from": "e2", "to": "e4"}
    )
    assert move.status_code == 200, move.get_json()
    result = move.get_json()["result"]
    assert result["ai"] is not None
    assert result["fen"] != payload["fen"]


def test_2048_replay(client, user):
    payload = start(client, "2048")["payload"]
    session = GameSession.query.order_by(GameSession.id.desc()).first()

    # Build a legal move list by replaying the same board locally.
    from playzone.games.g2048 import _slide, _spawn
    from playzone.games.rng import mulberry32

    rand = mulberry32(payload["seed"])
    board = [[0] * 4 for _ in range(4)]
    _spawn(board, rand)
    _spawn(board, rand)
    moves = []
    for _ in range(6):
        for candidate in (0, 1, 2, 3):
            probe = [row[:] for row in board]
            moved, _gained = _slide(probe, candidate)
            if moved:
                moves.append(candidate)
                board = probe
                _spawn(board, rand)
                break

    finish = client.post(
        f"/api/v1/sessions/{session.uuid}/finish", json={"moves": moves}
    )
    assert finish.status_code == 200, finish.get_json()
    assert finish.get_json()["score"] >= 0


def test_favorites_and_leaderboard(client, user):
    assert client.post("/api/v1/favorites/quiz").status_code == 200
    assert client.get("/api/v1/me").get_json()["state"]["favorites"] == ["quiz"]
    assert client.delete("/api/v1/favorites/quiz").status_code == 200

    board = client.get("/api/v1/leaderboard?scope=global").get_json()
    assert board["total"] == 1
    assert board["entries"][0]["username"] == "player"


def test_admin_permissions(client, user, admin):
    assert client.get("/api/v1/me").status_code == 200  # regular user
    client.post("/api/v1/auth/logout")
    client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "Admin12345"},
    )
    page = client.get("/admin")
    assert page.status_code == 200
    client.post("/api/v1/auth/logout")
    client.post(
        "/api/v1/auth/login",
        json={"email": "player@example.com", "password": "Password123"},
    )
    assert client.get("/admin").status_code == 403
