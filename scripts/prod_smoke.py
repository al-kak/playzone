"""Verify a *running* PLAYZONE instance over HTTP/WebSocket.

Works against localhost or a public HTTPS deployment:

    python scripts/prod_smoke.py https://playzone.onrender.com
    PZ_URL=https://playzone.onrender.com python scripts/prod_smoke.py

It exercises the real network stack (cookies, CSRF, assets, games, database
persistence, leaderboards, admin protection and Socket.IO multiplayer).
"""

import argparse
import json
import os
import re
import sys
import threading
import time
import uuid

import requests

try:
    import socketio
except ImportError:  # pragma: no cover - dev-only dependency
    socketio = None

UA = "playzone-prod-check/1.0"
PASSWORD = "ProdCheck123!"
failures = []
notes = []


def check(name, ok, detail=""):
    print(("OK   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def info(name):
    notes.append(name)
    print("     " + name)


def csrf_from(html):
    match = re.search(r'name="csrf-token" content="([^"]+)"', html)
    return match.group(1) if match else ""


def api(session, method, url, csrf, **kwargs):
    headers = kwargs.pop("headers", {})
    headers.setdefault("X-CSRFToken", csrf)
    headers.setdefault("Accept", "application/json")
    return session.request(method, url, headers=headers, timeout=90, **kwargs)


def register(base, session, tag):
    """Create a fresh account and return (csrf, email, username, password)."""
    html = session.get(base + "/register", timeout=90).text
    csrf = csrf_from(html)
    email = f"prodcheck-{tag}@example.com"
    username = f"prod{tag}"
    response = api(
        session,
        "POST",
        base + "/api/v1/auth/register",
        csrf,
        json={"email": email, "username": username, "password": PASSWORD},
    )
    if response.status_code == 201:
        csrf = response.json().get("csrf") or csrf
    return csrf, email, username, response


def play_quiz(base, session, csrf, attempts=3):
    """Finish a quiz; retry until the score is non-zero (leaderboard entry)."""
    last = None
    for _ in range(attempts):
        started = api(session, "POST", base + "/api/v1/sessions", csrf, json={"game": "quiz", "difficulty": 1})
        if started.status_code != 200:
            return None, started
        data = started.json()
        sid = data["session"]["id"]
        for _question in data["payload"]["questions"]:
            api(session, "POST", f"{base}/api/v1/sessions/{sid}/event", csrf, json={"ready": True})
            api(session, "POST", f"{base}/api/v1/sessions/{sid}/event", csrf, json={"choice": 0})
            # Respect the server's minimum session duration (anti-cheat).
            time.sleep(0.25)
        finished = api(session, "POST", f"{base}/api/v1/sessions/{sid}/finish", csrf, json={})
        last = finished
        if finished.status_code == 200 and finished.json().get("score", 0) > 0:
            return finished.json(), finished
    return None, last


def play_chess(base, session, csrf):
    started = api(session, "POST", base + "/api/v1/sessions", csrf, json={"game": "chess", "difficulty": 1})
    if started.status_code != 200:
        return started, None
    data = started.json()
    sid = data["session"]["id"]
    fen_before = data["payload"]["fen"]
    move = api(
        session,
        "POST",
        f"{base}/api/v1/sessions/{sid}/event",
        csrf,
        json={"from": "e2", "to": "e4"},
    )
    api(session, "POST", f"{base}/api/v1/sessions/{sid}/abandon", csrf, json={})
    return move, fen_before


def wait_for(predicate, timeout=20.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.1)
    return predicate()


def multiplayer(base, user_a, user_b):
    """Create a room over REST, join over Socket.IO and play two moves."""
    if socketio is None:
        check("multiplayer (socket.io client available)", False, "python-socketio missing")
        return

    session_a, csrf_a, _ = user_a
    session_b, csrf_b, _ = user_b

    created = api(session_a, "POST", base + "/api/v1/rooms", csrf_a, json={"public": False})
    if created.status_code != 200:
        check("multiplayer room created", False, str(created.status_code))
        return
    code = created.json()["room"]["code"]
    check("multiplayer room created", True)

    joined = api(session_b, "POST", base + "/api/v1/rooms/join", csrf_b, json={"code": code})
    check("multiplayer room joined", joined.status_code == 200, str(joined.status_code))

    cookie_a = "; ".join(f"{c.name}={c.value}" for c in session_a.cookies)
    cookie_b = "; ".join(f"{c.name}={c.value}" for c in session_b.cookies)

    state_a = {}
    state_b = {}
    errors = []
    lock = threading.Lock()

    def make_client(cookie, store):
        client = socketio.Client(reconnection=False, request_timeout=30)

        @client.on("room:state")
        def _state(payload):
            with lock:
                store.clear()
                store.update(payload or {})

        @client.on("room:error")
        def _error(payload):
            with lock:
                errors.append(payload)

        return client

    client_a = make_client(cookie_a, state_a)
    client_b = make_client(cookie_b, state_b)
    try:
        client_a.connect(base, headers={"Cookie": cookie_a}, transports=["polling"], wait_timeout=30)
        client_b.connect(base, headers={"Cookie": cookie_b}, transports=["polling"], wait_timeout=30)
        check("multiplayer socket connected", client_a.connected and client_b.connected)

        client_a.emit("room:join", {"code": code})
        client_b.emit("room:join", {"code": code})
        check(
            "multiplayer room state received",
            wait_for(lambda: state_a.get("fen") and state_b.get("fen")),
        )

        client_a.emit("room:move", {"code": code, "from": "e2", "to": "e4"})
        moved = wait_for(lambda: state_b.get("last") == "e2e4" or "4P3" in str(state_b.get("fen", "")))
        check("multiplayer move applied", moved, str(state_b)[:160])

        if moved:
            client_b.emit("room:move", {"code": code, "from": "e7", "to": "e5"})
            check(
                "multiplayer reply applied",
                wait_for(lambda: state_a.get("last") == "e7e5" or "4p3" in str(state_a.get("fen", ""))),
            )

        client_b.emit("room:resign", {"code": code})
        check(
            "multiplayer resign finishes game",
            wait_for(lambda: state_a.get("status") == "finished" or state_a.get("result")),
        )
        check("multiplayer had no server errors", not errors, str(errors)[:160])
    except Exception as exc:  # noqa: BLE001 - report, don't crash the run
        check("multiplayer socket flow", False, f"{type(exc).__name__}: {exc}")
    finally:
        for client in (client_a, client_b):
            try:
                if client.connected:
                    client.disconnect()
            except Exception:  # noqa: BLE001
                pass


def main(base):
    base = base.rstrip("/")
    started_at = time.time()
    print(f"PLAYZONE production check -> {base}\n")

    session = requests.Session()
    session.headers["User-Agent"] = UA

    # --- Pages, headers, assets -------------------------------------------
    home = session.get(base + "/", timeout=90)
    check("home page 200", home.status_code == 200, str(home.status_code))
    check("home page renders PLAYZONE", "PLAYZONE" in home.text)
    check("static assets are cache-busted", "?v=" in home.text)
    check(
        "content security policy present",
        "default-src 'self'" in home.headers.get("Content-Security-Policy", ""),
    )
    if base.startswith("https"):
        check(
            "HSTS header present",
            "max-age=" in home.headers.get("Strict-Transport-Security", ""),
            home.headers.get("Strict-Transport-Security", ""),
        )
    info(f"home latency: {int((time.time() - started_at) * 1000)} ms")

    assets = sorted(set(re.findall(r'(?:src|href)="(/static/[^"?]+)', home.text)))
    broken = []
    for path in assets:
        response = session.get(base + path, timeout=90)
        if response.status_code != 200 or not response.content:
            broken.append(f"{path}={response.status_code}")
    check(f"all {len(assets)} static assets load", not broken, ", ".join(broken))

    pages = [
        "/login",
        "/register",
        "/explore",
        "/leaderboard",
        "/challenges",
        "/achievements",
        "/profile",
        "/friends",
        "/notifications",
        "/settings",
        "/multiplayer",
        "/game/quiz",
        "/about",
        "/help",
        "/contact",
        "/privacy",
        "/terms",
    ]
    bad_pages = []
    for path in pages:
        response = session.get(base + path, timeout=90)
        if response.status_code != 200:
            bad_pages.append(f"{path}={response.status_code}")
    check(f"all {len(pages)} pages return 200", not bad_pages, ", ".join(bad_pages))

    for locale in ("en", "fr", "ar"):
        response = session.get(f"{base}/i18n/{locale}.json", timeout=90)
        try:
            keys = len(response.json())
        except ValueError:
            keys = 0
        check(f"i18n {locale} loads ({keys} keys)", response.status_code == 200 and keys > 400)

    # --- Guest gates -------------------------------------------------------
    guest_admin = requests.get(base + "/admin", timeout=90, allow_redirects=False)
    check("guest blocked from /admin", guest_admin.status_code in (301, 302, 303, 401, 403), str(guest_admin.status_code))
    health = session.get(base + "/healthz", timeout=90)
    check(
        "health endpoint reports healthy database",
        health.status_code == 200 and health.json().get("database") is True,
        str(health.status_code),
    )

    # --- Registration / login / logout ------------------------------------
    tag = uuid.uuid4().hex[:8]
    csrf, email, username, registered = register(base, session, tag)
    check("registration succeeds", registered.status_code == 201, registered.text[:120])
    if registered.status_code != 201:
        print("\nCannot continue without an account.")
        return finish()

    set_cookie = registered.headers.get("Set-Cookie", "")
    check("session cookie is HttpOnly", "HttpOnly" in set_cookie, set_cookie[:120])
    if base.startswith("https"):
        check("session cookie is Secure", "Secure" in set_cookie, set_cookie[:120])
    check("session cookie is SameSite=Lax", "SameSite=Lax" in set_cookie.replace(" ", ""), set_cookie[:120])

    me = session.get(base + "/api/v1/me", timeout=90)
    me_user = me.json().get("state", {}).get("user", {}) if me.status_code == 200 else {}
    check("authenticated /me works", me.status_code == 200 and me_user.get("username") == username)

    logout = api(session, "POST", base + "/api/v1/auth/logout", csrf, json={})
    check("logout succeeds", logout.status_code == 200, str(logout.status_code))
    if logout.status_code == 200:
        csrf = logout.json().get("csrf") or csrf
    check("session invalid after logout", session.get(base + "/api/v1/me", timeout=90).status_code == 401)

    login = api(session, "POST", base + "/api/v1/auth/login", csrf, json={"email": email, "password": PASSWORD})
    check("login succeeds", login.status_code == 200, login.text[:120])
    if login.status_code == 200:
        csrf = login.json().get("csrf") or csrf

    # --- Games -------------------------------------------------------------
    quiz, quiz_response = play_quiz(base, session, csrf)
    check("quiz completes with a score", bool(quiz and quiz.get("score", 0) > 0), str(quiz_response.text)[:160] if quiz_response else "no response")

    chess_move, fen_before = play_chess(base, session, csrf)
    ok_move = (
        chess_move is not None
        and chess_move.status_code == 200
        and chess_move.json().get("result", {}).get("fen") != fen_before
        and chess_move.json().get("result", {}).get("ai")
    )
    check("chess accepts a move and replies (AI)", bool(ok_move))

    for game in ("2048", "memory", "word"):
        started = api(session, "POST", base + "/api/v1/sessions", csrf, json={"game": game, "difficulty": 2})
        started_ok = started.status_code == 200
        if started_ok:
            api(session, "POST", f"{base}/api/v1/sessions/{started.json()['session']['id']}/abandon", csrf, json={})
        check(f"{game} session starts", started_ok, str(started.status_code))

    # --- Persistence, profile, leaderboard --------------------------------
    profile = session.get(f"{base}/api/v1/users/{username}", timeout=90)
    played = profile.json().get("profile", {}).get("games", 0) if profile.status_code == 200 else 0
    check("database persisted the played games", profile.status_code == 200 and played >= 1, f"games_played={played}")

    global_board = session.get(base + "/api/v1/leaderboard?scope=global", timeout=90)
    rows = global_board.json().get("entries", []) if global_board.status_code == 200 else []
    check("global leaderboard lists the player", any(row.get("username") == username for row in rows))
    weekly = session.get(base + "/api/v1/leaderboard?scope=weekly&game=quiz", timeout=90)
    check("weekly per-game leaderboard works", weekly.status_code == 200)

    # --- Multiplayer -------------------------------------------------------
    tag_b = uuid.uuid4().hex[:8]
    session_b = requests.Session()
    session_b.headers["User-Agent"] = UA
    csrf_b, email_b, username_b, registered_b = register(base, session_b, tag_b)
    check("second account registers", registered_b.status_code == 201, registered_b.text[:120])
    if registered_b.status_code == 201:
        multiplayer(base, (session, csrf, username), (session_b, csrf_b, username_b))

    # --- Summary -----------------------------------------------------------
    elapsed = time.time() - started_at
    print()
    if notes:
        for note in notes:
            print("     " + note)
    print(f"Finished in {elapsed:.1f}s")
    return finish()


def finish():
    print()
    if failures:
        print(f"FAILED CHECKS: {len(failures)}")
        for name in failures:
            print(" - " + name)
        return 1
    print("ALL PRODUCTION CHECKS PASSED")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", nargs="?", default=os.environ.get("PZ_URL", "http://127.0.0.1:5000"))
    args = parser.parse_args()
    sys.exit(main(args.base))
