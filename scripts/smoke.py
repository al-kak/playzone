import json
import sys

sys.path.insert(0, ".")

from playzone import create_app
from playzone.config import TestConfig
from playzone.extensions import db
from playzone.models import User
from playzone.security import hash_password
from playzone.seed import seed_all

app = create_app(TestConfig)
with app.app_context():
    db.create_all()
    seed_all()
    admin = User(
        email="admin@example.com",
        username="admin",
        password_hash=hash_password("Admin12345"),
        role="admin",
        email_verified=True,
    )
    db.session.add(admin)
    db.session.commit()

client = app.test_client()

failures = []


def check(label, response, expected=200):
    status = response.status_code
    ok = status == expected
    if not ok:
        failures.append((label, status, expected, response.get_data(as_text=True)[:200]))
    print(("OK  " if ok else "FAIL"), label, status)


# Guest pages
for path in ["/", "/explore", "/game/quiz", "/leaderboard", "/challenges", "/achievements",
             "/friends", "/multiplayer", "/about", "/help", "/contact", "/privacy", "/terms",
             "/login", "/register", "/forgot", "/i18n/en.json", "/i18n/fr.json", "/i18n/ar.json",
             "/game/2048", "/game/memory", "/game/chess", "/game/word"]:
    check("GET " + path, client.get(path))

check("guest play gate", client.get("/play/quiz"))
check("guest profile gate", client.get("/profile"))
check("guest admin", client.get("/admin"), 302)
check("404", client.get("/nope"), 404)
check("bad locale", client.get("/i18n/xx.json"), 404)

# Register + pages
r = client.post("/api/v1/auth/register", json={"username": "smoke", "email": "smoke@example.com", "password": "Password123"})
check("register", r, 201)
for path in ["/play/quiz", "/play/memory", "/play/2048", "/play/chess", "/play/word",
             "/profile", "/settings", "/notifications", "/friends", "/player/smoke"]:
    check("auth GET " + path, client.get(path))

# Quiz full flow
r = client.post("/api/v1/sessions", json={"game": "quiz", "difficulty": 2})
check("quiz start", r)
quiz = r.get_json()
sid = quiz["session"]["id"]
from playzone.models import QuizQuestion
for q in quiz["payload"]["questions"]:
    with app.app_context():
        row = db.session.get(QuizQuestion, q["id"])
        answer = row.answer
    check("quiz answer " + str(q["id"]), client.post(f"/api/v1/sessions/{sid}/event", json={"choice": answer}))
check("quiz finish", client.post(f"/api/v1/sessions/{sid}/finish", json={}))

# Quiz timeout path
r = client.post("/api/v1/sessions", json={"game": "quiz", "difficulty": 1})
sid = r.get_json()["session"]["id"]
check("quiz timeout", client.post(f"/api/v1/sessions/{sid}/event", json={"choice": -1, "timeout": True}))
check("quiz abandon", client.post(f"/api/v1/sessions/{sid}/abandon", json={}))

# Word flow
r = client.post("/api/v1/sessions", json={"game": "word", "category": "food"})
check("word start", r)
word_payload = r.get_json()["payload"]
assert word_payload["display"] == [None] * word_payload["length"]
sid = r.get_json()["session"]["id"]
with app.app_context():
    from playzone.models import GameSession
    word = GameSession.query.filter_by(uuid=sid).first().state["word"].upper()
for letter in sorted(set(word)):
    check("word letter " + letter, client.post(f"/api/v1/sessions/{sid}/event", json={"letter": letter}))
check("word finish", client.post(f"/api/v1/sessions/{sid}/finish", json={}))

# Memory flow
r = client.post("/api/v1/sessions", json={"game": "memory", "difficulty": 2})
check("memory start", r)
mp = r.get_json()["payload"]
sid = r.get_json()["session"]["id"]
with app.app_context():
    deck = GameSession.query.filter_by(uuid=sid).first().state["deck"]
seen = {}
pairs = []
for i, v in enumerate(deck):
    if v in seen:
        pairs.append((seen.pop(v), i))
    else:
        seen[v] = i
for a, b in pairs:
    check("memory flip a", client.post(f"/api/v1/sessions/{sid}/event", json={"index": a}))
    check("memory flip b", client.post(f"/api/v1/sessions/{sid}/event", json={"index": b}))
check("memory finish", client.post(f"/api/v1/sessions/{sid}/finish", json={}))

# Chess local flow (scholar-ish legal moves only)
r = client.post("/api/v1/sessions", json={"game": "chess", "mode": "local"})
check("chess start", r)
sid = r.get_json()["session"]["id"]
for frm, to in [("e2", "e4"), ("e7", "e5"), ("g1", "f3"), ("b8", "c6")]:
    check(f"chess {frm}{to}", client.post(f"/api/v1/sessions/{sid}/event", json={"from": frm, "to": to}))
check("chess abandon", client.post(f"/api/v1/sessions/{sid}/abandon", json={}))

# Chess CPU flow
r = client.post("/api/v1/sessions", json={"game": "chess", "mode": "cpu", "difficulty": 1})
check("chess cpu start", r)
sid = r.get_json()["session"]["id"]
check("chess cpu move", client.post(f"/api/v1/sessions/{sid}/event", json={"from": "e2", "to": "e4"}))
check("chess cpu illegal", client.post(f"/api/v1/sessions/{sid}/event", json={"from": "e4", "to": "e8"}), 400)
check("chess cpu abandon", client.post(f"/api/v1/sessions/{sid}/abandon", json={}))

# 2048 replay with a deterministic valid sequence
r = client.post("/api/v1/sessions", json={"game": "2048"})
check("2048 start", r)
sid = r.get_json()["session"]["id"]
check("2048 no moves", client.post(f"/api/v1/sessions/{sid}/finish", json={"moves": []}), 400)
check("2048 finish", client.post(f"/api/v1/sessions/{sid}/finish", json={"moves": [0, 1, 2, 3]}))

# Leaderboards / social / notifications
for path in ["/api/v1/leaderboard?scope=global", "/api/v1/leaderboard?scope=weekly",
             "/api/v1/leaderboard?scope=monthly", "/api/v1/leaderboard?scope=global&game=quiz",
             "/api/v1/friends", "/api/v1/notifications", "/api/v1/me", "/api/v1/rooms"]:
    check("API " + path, client.get(path))

check("settings locale", client.patch("/api/v1/me/settings", json={"locale": "fr"}))
check("settings theme", client.patch("/api/v1/me/settings", json={"theme": "light"}))
check("settings bad locale", client.patch("/api/v1/me/settings", json={"locale": "xx"}), 400)
check("favorite add", client.post("/api/v1/favorites/quiz", json={}))
check("favorite remove", client.delete("/api/v1/favorites/quiz"))
check("logout", client.post("/api/v1/auth/logout", json={}))

# Admin login + pages
r = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "Admin12345"})
check("admin login", r)
for path in ["/admin", "/admin/users", "/admin/questions", "/admin/reports", "/admin/leaderboard"]:
    check("admin GET " + path, client.get(path))

print()
if failures:
    print("FAILURES:", len(failures))
    for item in failures:
        print(item)
    sys.exit(1)
print("ALL SMOKE CHECKS PASSED")
