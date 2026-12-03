import json
from pathlib import Path

from playzone.extensions import db
from playzone.models import GameSession, QuizQuestion, Report, User


def register(client, username, email=None):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "email": email or f"{username}@example.com",
            "password": "Password123",
        },
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()


def test_i18n_route_and_parity(client):
    base = Path(__file__).resolve().parent.parent / "translations"
    tables = {
        locale: json.loads((base / f"{locale}.json").read_text(encoding="utf-8"))
        for locale in ("en", "fr", "ar")
    }
    assert set(tables["en"]) == set(tables["fr"]) == set(tables["ar"])
    assert len(tables["en"]) > 400
    for locale in ("en", "fr", "ar"):
        response = client.get(f"/i18n/{locale}.json")
        assert response.status_code == 200
        assert response.get_json() == tables[locale]
    assert client.get("/i18n/xx.json").status_code == 404


def test_public_pages_and_access_control(client, user):
    for path in [
        "/", "/explore", "/game/quiz", "/game/memory", "/game/2048", "/game/chess",
        "/game/word", "/leaderboard", "/challenges", "/achievements", "/friends",
        "/multiplayer", "/about", "/help", "/contact", "/privacy", "/terms",
        "/player/player",
    ]:
        response = client.get(path)
        assert response.status_code == 200, path
    # Signed-in users are redirected away from auth screens.
    for path in ("/login", "/register", "/forgot"):
        assert client.get(path).status_code == 302
    # A signed-in non-admin must not reach the dashboard.
    assert client.get("/admin").status_code == 403
    assert client.get("/admin/users").status_code == 403
    # Guests can browse, are redirected from admin and the auth screens render.
    client.post("/api/v1/auth/logout")
    assert client.get("/admin").status_code == 302
    assert client.get("/play/quiz").status_code == 200
    for path in ("/login", "/register", "/forgot"):
        assert client.get(path).status_code == 200


def test_quiz_ready_timeout_and_finish(client, user):
    response = client.post("/api/v1/sessions", json={"game": "quiz", "difficulty": 1})
    assert response.status_code == 200
    body = response.get_json()
    session = GameSession.query.order_by(GameSession.id.desc()).first()
    assert len(body["payload"]["questions"]) == 8
    # The clock can be started once per question, and repeated calls are harmless.
    first = client.post(f"/api/v1/sessions/{session.uuid}/event", json={"ready": True})
    assert first.status_code == 200 and first.get_json()["result"]["ready"] is True
    again = client.post(f"/api/v1/sessions/{session.uuid}/event", json={"ready": True})
    assert again.status_code == 200
    # Timing out is a valid event and advances the quiz.
    timeout = client.post(
        f"/api/v1/sessions/{session.uuid}/event", json={"choice": -1, "timeout": True}
    )
    assert timeout.status_code == 200
    assert timeout.get_json()["result"]["correct"] is False
    assert timeout.get_json()["result"]["index"] == 1
    finish = client.post(f"/api/v1/sessions/{session.uuid}/finish", json={})
    assert finish.status_code == 200
    assert finish.get_json()["result"] == "loss"
    assert finish.get_json()["payload"]["answered"] == 1


def test_memory_hides_deck_and_rejects_bad_index(client, user):
    response = client.post("/api/v1/sessions", json={"game": "memory", "difficulty": 1})
    assert response.status_code == 200
    payload = response.get_json()["payload"]
    assert "cards" not in payload and "deck" not in payload
    assert payload["count"] == payload["cols"] * payload["rows"]
    session = GameSession.query.order_by(GameSession.id.desc()).first()
    bad = client.post(f"/api/v1/sessions/{session.uuid}/event", json={"index": 999})
    assert bad.status_code == 400
    duplicate = client.post(f"/api/v1/sessions/{session.uuid}/event", json={"index": 0})
    assert duplicate.status_code == 200
    same = client.post(f"/api/v1/sessions/{session.uuid}/event", json={"index": 0})
    assert same.status_code == 400


def test_chess_rules_and_practice_mode(client, user):
    response = client.post("/api/v1/sessions", json={"game": "chess", "mode": "local"})
    assert response.status_code == 200
    session = GameSession.query.order_by(GameSession.id.desc()).first()
    illegal = client.post(
        f"/api/v1/sessions/{session.uuid}/event", json={"from": "e2", "to": "e5"}
    )
    assert illegal.status_code == 400
    for origin, target in [("e2", "e4"), ("e7", "e5"), ("g1", "f3"), ("b8", "c6")]:
        move = client.post(
            f"/api/v1/sessions/{session.uuid}/event",
            json={"from": origin, "to": target},
        )
        assert move.status_code == 200, move.get_json()
        assert move.get_json()["result"]["turn"] in ("w", "b")
    finish = client.post(f"/api/v1/sessions/{session.uuid}/finish", json={})
    assert finish.status_code == 200
    assert finish.get_json()["result"] == "draw"
    assert finish.get_json()["score"] == 0
    assert finish.get_json()["payload"]["practice"] is True


def test_2048_replay_validation(client, user):
    response = client.post("/api/v1/sessions", json={"game": "2048"})
    assert response.status_code == 200
    payload = response.get_json()["payload"]
    assert "seed" in payload
    session = GameSession.query.order_by(GameSession.id.desc()).first()
    assert client.post(
        f"/api/v1/sessions/{session.uuid}/finish", json={"moves": []}
    ).status_code == 400
    assert client.post(
        f"/api/v1/sessions/{session.uuid}/finish", json={"moves": [9]}
    ).status_code == 400

    # A no-op move is rejected, so build a move that really shifts this seed.
    from playzone.games.g2048 import _slide, _spawn
    from playzone.games.rng import mulberry32

    rand = mulberry32(payload["seed"])
    board = [[0] * 4 for _ in range(4)]
    _spawn(board, rand)
    _spawn(board, rand)
    legal = next(
        d for d in (0, 1, 2, 3) if _slide([row[:] for row in board], d)[0]
    )
    assert client.post(
        f"/api/v1/sessions/{session.uuid}/finish", json={"moves": [legal]}
    ).status_code == 200


def test_friend_flow_and_room_permissions(app, client, user):
    other = app.test_client()
    register(other, "second", "second@example.com")

    sent = client.post("/api/v1/friends/request", json={"username": "second"})
    assert sent.status_code == 200, sent.get_json()
    incoming = other.get("/api/v1/friends").get_json()["incoming"]
    assert [row["username"] for row in incoming] == ["player"]
    assert other.post("/api/v1/friends/player/accept", json={}).status_code == 200
    friends = client.get("/api/v1/friends").get_json()["friends"]
    assert [row["username"] for row in friends] == ["second"]

    room = client.post("/api/v1/rooms", json={"public": True}).get_json()["room"]
    assert client.post("/api/v1/rooms/join", json={"code": room["code"]}).status_code == 200
    # A player outside the room cannot read chat or force it closed.
    assert other.get(f"/api/v1/rooms/{room['code']}/messages").status_code == 403
    assert other.post(f"/api/v1/rooms/{room['code']}/leave", json={}).status_code == 403
    assert client.post(
        f"/api/v1/rooms/{room['code']}/invite", json={"username": "second"}
    ).status_code == 200


def test_notifications_can_be_marked_read(client, user):
    notes = client.get("/api/v1/notifications").get_json()
    assert notes["notifications"]
    read = client.post("/api/v1/notifications/read", json={"all": True})
    assert read.status_code == 200
    assert read.get_json()["unread"] == 0
    cleared = client.delete("/api/v1/notifications")
    assert cleared.status_code == 200
    assert cleared.get_json()["notifications"] == []


def test_leaderboard_scopes_and_game_filter(client, user):
    for scope in ("global", "weekly", "monthly"):
        response = client.get(f"/api/v1/leaderboard?scope={scope}")
        assert response.status_code == 200
        assert response.get_json()["scope"] == scope
    filtered = client.get("/api/v1/leaderboard?scope=global&game=quiz")
    assert filtered.status_code == 200
    assert filtered.get_json()["game"] == "quiz"
    assert client.get("/api/v1/leaderboard?scope=nope").status_code == 200


def test_admin_can_moderate_and_add_questions(app, client, admin):
    register(client, "player")
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "Admin12345"},
    )
    assert login.status_code == 200
    assert client.get("/admin").status_code == 200

    before = QuizQuestion.query.count()
    added = client.post(
        "/admin/questions",
        data={
            "locale": "en",
            "prompt": "Which test is this?",
            "option1": "A", "option2": "B", "option3": "C", "option4": "D",
            "answer": "0", "difficulty": "2", "category": "tests",
            "explanation": "Added by the test suite.",
        },
    )
    assert added.status_code == 302
    assert QuizQuestion.query.count() == before + 1

    target = User.query.filter_by(username="player").first()
    suspended = client.post(
        f"/admin/users/{target.id}/status", data={"action": "suspend"}
    )
    assert suspended.status_code == 302
    assert db.session.get(User, target.id).status == "suspended"

    report = Report(reporter_id=target.id, target_type="user", target_id="admin", reason="other")
    db.session.add(report)
    db.session.commit()
    resolved = client.post(f"/admin/reports/{report.id}/resolve")
    assert resolved.status_code == 302
    assert db.session.get(Report, report.id).status == "resolved"
