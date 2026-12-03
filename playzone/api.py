import secrets
import string
from datetime import timedelta
from uuid import uuid4

from flask import Blueprint, jsonify, request
from flask_login import current_user
from sqlalchemy import case, func, or_

from .extensions import db, limiter, socketio
from .games import event as game_event
from .games import start as game_start
from .mailer import send_contact
from .models import (
    Achievement,
    Block,
    Challenge,
    ChatMessage,
    ContactMessage,
    Favorite,
    Friendship,
    Game,
    GameEvent,
    GameSession,
    Notification,
    Report,
    Room,
    User,
    UserAchievement,
    utcnow,
)
from .security import (
    EMAIL_RE,
    USERNAME_RE,
    api_error,
    api_login_required,
    hash_password,
    password_error,
    verify_password,
)
from .services import (
    award_achievements,
    bootstrap,
    finish_session,
    leaderboard,
    level_for,
    notify,
    refresh_challenges,
    user_rank,
)

bp = Blueprint("api", __name__, url_prefix="/api/v1")

REPORT_REASONS = {"spam", "abuse", "cheat", "other"}
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def data():
    return request.get_json(silent=True) or {}


def ok(**extra):
    return jsonify({"ok": True, **extra})


def validation(fields, status=400):
    return jsonify({"error": {"code": "validation", "fields": fields}}), status


def clamp_difficulty(value):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return 1
    return min(3, max(1, value))


def current_state():
    return bootstrap(current_user)


# --------------------------------------------------------------------------
# Account
# --------------------------------------------------------------------------
@bp.get("/me")
@api_login_required
def me():
    return {"ok": True, "state": current_state()}


@bp.patch("/me")
@api_login_required
def update_me():
    body = data()
    fields = {}
    if "username" in body:
        username = str(body["username"]).strip()
        if not USERNAME_RE.match(username):
            fields["username"] = "name_err"
        elif User.query.filter(User.username.ilike(username), User.id != current_user.id).first():
            fields["username"] = "name_taken"
        else:
            current_user.username = username
    if "bio" in body:
        bio = str(body["bio"]).strip()
        if len(bio) > 280:
            fields["bio"] = "bio_err"
        else:
            current_user.bio = bio
    if fields:
        return validation(fields)
    db.session.commit()
    return ok(state=current_state())


@bp.patch("/me/settings")
@api_login_required
def update_settings():
    body = data()
    fields = {}
    if "locale" in body:
        locale = str(body["locale"])
        if locale not in ("en", "fr", "ar"):
            fields["locale"] = "bad_locale"
        else:
            current_user.locale = locale
    if "theme" in body:
        theme = str(body["theme"])
        if theme not in ("dark", "light"):
            fields["theme"] = "bad_theme"
        else:
            current_user.theme = theme
    if "sound" in body:
        current_user.sound = bool(body["sound"])
    if fields:
        return validation(fields)
    db.session.commit()
    return ok(state=current_state())


@bp.delete("/me")
@api_login_required
@limiter.limit("3 per hour")
def delete_me():
    password = str(data().get("password") or "")
    if not verify_password(current_user.password_hash, password):
        return validation({"password": "bad_password"})
    user = current_user
    user.status = "deleted"
    user.email = f"deleted+{user.id}@playzone.invalid"
    user.username = f"deleted_{user.id}"
    user.bio = ""
    user.session_version += 1
    db.session.commit()
    from flask_login import logout_user

    logout_user()
    return ok()


@bp.get("/users/<username>")
def public_profile(username):
    user = User.query.filter(User.username.ilike(username), User.status == "active").first()
    if user is None:
        return api_error("User not found", 404, "not_found")
    unlocked = {
        row.achievement_slug for row in UserAchievement.query.filter_by(user_id=user.id)
    }
    achievements = [
        {
            "slug": a.slug,
            "goal": a.goal,
            "icon": a.icon,
            "unlocked": a.slug in unlocked,
        }
        for a in Achievement.query.order_by(Achievement.sort)
    ]
    stats = (
        db.session.query(
            GameSession.game_slug,
            func.count(GameSession.id),
            func.max(GameSession.score),
            func.coalesce(func.sum(case((GameSession.result == "win", 1), else_=0)), 0),
        )
        .filter_by(user_id=user.id, status="finished", validated=True)
        .group_by(GameSession.game_slug)
        .all()
    )
    return {
        "ok": True,
        "profile": {
            "username": user.username,
            "bio": user.bio,
            "level": user.level,
            "xp": user.xp,
            "points": user.points,
            "games": user.games_played,
            "wins": user.wins,
            "rank": user_rank(user),
            "online": bool(
                user.last_seen_at and (utcnow() - user.last_seen_at).total_seconds() < 120
            ),
            "member_since": user.created_at.strftime("%Y-%m"),
            "achievements": achievements,
            "games_stats": [
                {"game": row[0], "games": row[1], "best": row[2], "wins": int(row[3] or 0)}
                for row in stats
            ],
        },
    }


# --------------------------------------------------------------------------
# Games & sessions
# --------------------------------------------------------------------------
@bp.get("/games")
def games():
    rows = Game.query.filter_by(enabled=True).order_by(Game.sort).all()
    return {
        "ok": True,
        "games": [
            {
                "slug": g.slug,
                "category": g.category,
                "difficulty": g.difficulty,
                "time": g.time_min,
            }
            for g in rows
        ],
    }


@bp.post("/sessions")
@api_login_required
@limiter.limit("180 per hour")
def start_session():
    body = data()
    slug = str(body.get("game") or "")
    game = db.session.get(Game, slug)
    if game is None or not game.enabled:
        return api_error("Unknown game", 404, "not_found")

    difficulty = clamp_difficulty(body.get("difficulty", game.difficulty))
    mode = str(body.get("mode") or "solo")
    if slug == "chess":
        if mode not in ("cpu", "local"):
            mode = "cpu"
    else:
        mode = "solo"

    GameSession.query.filter_by(
        user_id=current_user.id, status="active"
    ).update({"status": "abandoned"})

    session = GameSession(
        uuid=str(uuid4()),
        user_id=current_user.id,
        game_slug=slug,
        mode=mode,
        difficulty=difficulty,
        seed=secrets.randbelow(2**31),
        state={"locale": current_user.locale},
        client_meta={
            "ua": request.headers.get("User-Agent", "")[:180],
            "ip": request.remote_addr,
        },
    )
    db.session.add(session)
    db.session.flush()
    try:
        payload = game_start(session, category=body.get("category"))
    except ValueError as exc:
        db.session.rollback()
        return api_error(str(exc), 400, "game_error")
    db.session.commit()
    return ok(
        session={
            "id": session.uuid,
            "game": slug,
            "difficulty": difficulty,
            "mode": mode,
        },
        payload=payload,
    )


def _session_or_404(session_uuid):
    return GameSession.query.filter_by(
        uuid=session_uuid, user_id=current_user.id
    ).first()


@bp.post("/sessions/<session_uuid>/event")
@api_login_required
@limiter.limit("600 per hour")
def session_event(session_uuid):
    session = _session_or_404(session_uuid)
    if session is None:
        return api_error("Session not found", 404, "not_found")
    if session.status != "active":
        return api_error("Session is closed", 409, "closed")
    body = data()
    try:
        result = game_event(session, body)
    except ValueError as exc:
        return api_error(str(exc), 400, "illegal")
    seq = GameEvent.query.filter_by(session_id=session.id).count()
    db.session.add(
        GameEvent(session_id=session.id, seq=seq, type=session.game_slug, payload=body)
    )
    db.session.commit()
    return ok(result=result)


@bp.post("/sessions/<session_uuid>/finish")
@api_login_required
@limiter.limit("120 per hour")
def session_finish(session_uuid):
    session = _session_or_404(session_uuid)
    if session is None:
        return api_error("Session not found", 404, "not_found")
    try:
        outcome = finish_session(session, data())
    except ValueError as exc:
        return api_error(str(exc), 400, "illegal")
    return ok(state=current_state(), **outcome)


@bp.post("/sessions/<session_uuid>/abandon")
@api_login_required
def session_abandon(session_uuid):
    session = _session_or_404(session_uuid)
    if session and session.status == "active":
        session.status = "abandoned"
        db.session.commit()
    return ok()


# --------------------------------------------------------------------------
# Leaderboard, achievements, challenges
# --------------------------------------------------------------------------
@bp.get("/leaderboard")
def get_leaderboard():
    scope = request.args.get("scope", "global")
    if scope not in ("global", "weekly", "monthly"):
        scope = "global"
    game = request.args.get("game") or None
    if game and db.session.get(Game, game) is None:
        game = None
    try:
        page = int(request.args.get("page", 1))
    except ValueError:
        page = 1
    result = leaderboard(scope=scope, game=game, page=page)
    if current_user.is_authenticated:
        result["me"] = current_user.username
        result["my_rank"] = user_rank(current_user)
    return ok(**result)


@bp.get("/achievements")
@api_login_required
def achievements():
    state = current_state()
    return ok(achievements=state["achievements"], stats=state["stats"])


@bp.get("/challenges")
@api_login_required
def challenges():
    state = current_state()
    return ok(challenges=state["challenges"])


# --------------------------------------------------------------------------
# Favorites & notifications
# --------------------------------------------------------------------------
@bp.post("/favorites/<slug>")
@api_login_required
def add_favorite(slug):
    if db.session.get(Game, slug) is None:
        return api_error("Unknown game", 404, "not_found")
    if db.session.get(Favorite, (current_user.id, slug)) is None:
        db.session.add(Favorite(user_id=current_user.id, game_slug=slug))
        db.session.commit()
        award_achievements(current_user)
        db.session.commit()
    return ok(favorites=[f.game_slug for f in current_user.favorites])


@bp.delete("/favorites/<slug>")
@api_login_required
def remove_favorite(slug):
    row = db.session.get(Favorite, (current_user.id, slug))
    if row is not None:
        db.session.delete(row)
        db.session.commit()
    return ok(favorites=[f.game_slug for f in current_user.favorites])


@bp.get("/notifications")
@api_login_required
def notifications():
    state = current_state()
    return ok(notifications=state["notifications"], unread=state["unread"])


@bp.post("/notifications/read")
@api_login_required
def read_notifications():
    body = data()
    query = Notification.query.filter_by(user_id=current_user.id)
    if not body.get("all"):
        ids = [int(i) for i in body.get("ids", []) if str(i).isdigit()]
        query = query.filter(Notification.id.in_(ids))
    now = utcnow()
    for note in query.filter(Notification.read_at.is_(None)).all():
        note.read_at = now
    db.session.commit()
    state = current_state()
    return ok(notifications=state["notifications"], unread=state["unread"])


@bp.delete("/notifications")
@api_login_required
def clear_notifications():
    Notification.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    return ok(notifications=[], unread=0)


# --------------------------------------------------------------------------
# Social
# --------------------------------------------------------------------------
def _pair(a, b):
    return (a, b) if a < b else (b, a)


def _friend_summary(user):
    return {
        "username": user.username,
        "level": user.level,
        "points": user.points,
        "online": bool(
            user.last_seen_at and (utcnow() - user.last_seen_at).total_seconds() < 120
        ),
    }


@bp.get("/friends")
@api_login_required
def friends_list():
    me = current_user.id
    rows = Friendship.query.filter(
        or_(Friendship.user_a == me, Friendship.user_b == me)
    ).all()
    friend_ids, incoming, outgoing = [], [], []
    for row in rows:
        other = row.user_b if row.user_a == me else row.user_a
        if row.status == "accepted":
            friend_ids.append(other)
        elif row.requested_by == me:
            outgoing.append(other)
        else:
            incoming.append(other)

    def users(ids):
        return {
            u.id: u for u in User.query.filter(User.id.in_(ids), User.status == "active").all()
        } if ids else {}

    fm, im, om = users(friend_ids), users(incoming), users(outgoing)
    blocked = [
        b.blocked_id
        for b in Block.query.filter_by(blocker_id=me).all()
    ]
    bm = users(blocked)
    return ok(
        friends=[_friend_summary(fm[i]) for i in friend_ids if i in fm],
        incoming=[{"username": im[i].username, "level": im[i].level} for i in incoming if i in im],
        outgoing=[{"username": om[i].username, "level": om[i].level} for i in outgoing if i in om],
        blocked=[{"username": bm[i].username} for i in blocked if i in bm],
    )


@bp.post("/friends/request")
@api_login_required
@limiter.limit("30 per hour")
def friend_request():
    username = str(data().get("username") or "").strip()
    target = User.query.filter(User.username.ilike(username), User.status == "active").first()
    if target is None:
        return api_error("User not found", 404, "not_found")
    if target.id == current_user.id:
        return api_error("You cannot add yourself", 400, "self")
    if Block.query.filter_by(blocker_id=target.id, blocked_id=current_user.id).first():
        return api_error("Request unavailable", 403, "blocked")
    if Block.query.filter_by(blocker_id=current_user.id, blocked_id=target.id).first():
        return api_error("Unblock this user first", 400, "blocked")
    a, b = _pair(current_user.id, target.id)
    existing = Friendship.query.filter_by(user_a=a, user_b=b).first()
    if existing is not None:
        return api_error("Request already exists", 409, "exists")
    db.session.add(
        Friendship(user_a=a, user_b=b, status="pending", requested_by=current_user.id)
    )
    notify(
        target,
        "n_friend",
        {"x": current_user.username},
        kind="friend",
        link="/friends",
    )
    db.session.commit()
    return ok()


def _friendship_with(username):
    target = User.query.filter(User.username.ilike(username), User.status == "active").first()
    if target is None:
        return None, None
    a, b = _pair(current_user.id, target.id)
    return target, Friendship.query.filter_by(user_a=a, user_b=b).first()


@bp.post("/friends/<username>/accept")
@api_login_required
def friend_accept(username):
    target, row = _friendship_with(username)
    if row is None or row.status != "pending":
        return api_error("Request not found", 404, "not_found")
    if row.requested_by == current_user.id:
        return api_error("Cannot accept your own request", 400, "self")
    row.status = "accepted"
    row.accepted_at = utcnow()
    notify(target, "n_friend_acc", {"x": current_user.username}, kind="friend", link="/friends")
    db.session.commit()
    return ok()


@bp.post("/friends/<username>/decline")
@api_login_required
def friend_decline(username):
    target, row = _friendship_with(username)
    if row is None or row.status != "pending":
        return api_error("Request not found", 404, "not_found")
    if row.requested_by == current_user.id:
        return api_error("Cannot decline your own request", 400, "self")
    db.session.delete(row)
    db.session.commit()
    return ok()


@bp.delete("/friends/<username>")
@api_login_required
def friend_remove(username):
    target, row = _friendship_with(username)
    if row is not None:
        db.session.delete(row)
        db.session.commit()
    return ok()


@bp.post("/users/<username>/block")
@api_login_required
def block_user(username):
    target = User.query.filter(User.username.ilike(username), User.status == "active").first()
    if target is None:
        return api_error("User not found", 404, "not_found")
    if target.id == current_user.id:
        return api_error("You cannot block yourself", 400, "self")
    if Block.query.filter_by(blocker_id=current_user.id, blocked_id=target.id).first() is None:
        db.session.add(Block(blocker_id=current_user.id, blocked_id=target.id))
        _, row = _friendship_with(username)
        if row is not None:
            db.session.delete(row)
        db.session.commit()
    return ok()


@bp.delete("/users/<username>/block")
@api_login_required
def unblock_user(username):
    target = User.query.filter(User.username.ilike(username)).first()
    if target:
        row = Block.query.filter_by(
            blocker_id=current_user.id, blocked_id=target.id
        ).first()
        if row:
            db.session.delete(row)
            db.session.commit()
    return ok()


@bp.post("/reports")
@api_login_required
@limiter.limit("20 per hour")
def create_report():
    body = data()
    reason = str(body.get("reason") or "other")
    target_type = str(body.get("target_type") or "user")
    target_id = str(body.get("target_id") or "")[:64]
    details = str(body.get("details") or "")[:500]
    if reason not in REPORT_REASONS or target_type not in ("user", "message", "room"):
        return api_error("Invalid report", 400, "bad_request")
    if not target_id:
        return api_error("Missing target", 400, "bad_request")
    db.session.add(
        Report(
            reporter_id=current_user.id,
            target_type=target_type,
            target_id=target_id,
            reason=reason,
            details=details,
        )
    )
    db.session.commit()
    return ok()


# --------------------------------------------------------------------------
# Rooms / multiplayer lobby
# --------------------------------------------------------------------------
def _new_code():
    for _ in range(20):
        code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(6))
        if Room.query.filter_by(code=code).first() is None:
            return code
    raise RuntimeError("could not allocate room code")


def _room_json(room):
    white = db.session.get(User, room.white_id) if room.white_id else None
    black = db.session.get(User, room.black_id) if room.black_id else None
    return {
        "code": room.code,
        "status": room.status,
        "fen": room.fen,
        "result": room.result,
        "public": room.is_public,
        "host": db.session.get(User, room.host_id).username if room.host_id else None,
        "white": _friend_summary(white) if white else None,
        "black": _friend_summary(black) if black else None,
        "my_color": "w" if room.white_id == current_user.id else ("b" if room.black_id == current_user.id else None),
        "created_at": room.created_at.isoformat(),
    }


@bp.get("/rooms")
@api_login_required
def list_rooms():
    rows = (
        Room.query.filter_by(status="waiting", is_public=True)
        .order_by(Room.created_at.desc())
        .limit(20)
        .all()
    )
    hosts = {
        u.id: u.username
        for u in User.query.filter(User.id.in_({r.host_id for r in rows})).all()
    } if rows else {}
    return ok(
        rooms=[
            {
                "code": room.code,
                "host": hosts.get(room.host_id),
                "created_at": room.created_at.isoformat(),
            }
            for room in rows
        ]
    )


@bp.post("/rooms")
@api_login_required
@limiter.limit("20 per hour")
def create_room():
    public = bool(data().get("public", True))
    room = Room(
        code=_new_code(),
        host_id=current_user.id,
        white_id=current_user.id,
        status="waiting",
        is_public=public,
        fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    )
    db.session.add(room)
    db.session.commit()
    return ok(room=_room_json(room))


def _room_by_code(code):
    return Room.query.filter_by(code=str(code or "").upper()).first()


@bp.post("/rooms/join")
@api_login_required
def join_room():
    room = _room_by_code(data().get("code"))
    if room is None:
        return api_error("Room not found", 404, "not_found")
    if current_user.id not in (room.white_id, room.black_id):
        if room.status != "waiting" or room.black_id is not None:
            return api_error("Room is full", 409, "full")
        room.black_id = current_user.id
        room.status = "active"
        room.updated_at = utcnow()
        db.session.commit()
        socketio.emit("room:refresh", {"code": room.code}, to=room.code)
        notify(
            db.session.get(User, room.host_id),
            "n_room_join",
            {"x": current_user.username, "c": room.code},
            kind="game",
            link=f"/multiplayer?room={room.code}",
        )
        db.session.commit()
    return ok(room=_room_json(room))


@bp.get("/rooms/<code>")
@api_login_required
def get_room(code):
    room = _room_by_code(code)
    if room is None:
        return api_error("Room not found", 404, "not_found")
    return ok(room=_room_json(room))


@bp.post("/rooms/<code>/leave")
@api_login_required
def leave_room(code):
    room = _room_by_code(code)
    if room is None:
        return api_error("Room not found", 404, "not_found")
    if current_user.id not in (room.white_id, room.black_id):
        return api_error("Forbidden", 403, "forbidden")
    if current_user.id == room.white_id and room.status == "waiting":
        db.session.delete(room)
    elif room.status == "active":
        room.status = "finished"
        room.result = "abandoned"
        room.updated_at = utcnow()
    code = room.code
    db.session.commit()
    socketio.emit("room:refresh", {"code": code}, to=code)
    return ok()


@bp.post("/rooms/<code>/invite")
@api_login_required
@limiter.limit("20 per hour")
def invite_to_room(code):
    room = _room_by_code(code)
    if room is None:
        return api_error("Room not found", 404, "not_found")
    if current_user.id not in (room.white_id, room.black_id):
        return api_error("Forbidden", 403, "forbidden")
    target = User.query.filter(
        User.username.ilike(str(data().get("username") or "")), User.status == "active"
    ).first()
    if target is None:
        return api_error("User not found", 404, "not_found")
    if target.id == current_user.id:
        return api_error("You are already in this room", 400, "self")
    a, b = _pair(current_user.id, target.id)
    friendship = Friendship.query.filter_by(user_a=a, user_b=b, status="accepted").first()
    if friendship is None:
        return api_error("You can only invite friends", 403, "not_friend")
    notify(
        target,
        "n_invite",
        {"x": current_user.username, "c": room.code},
        kind="game",
        link=f"/multiplayer?room={room.code}",
    )
    db.session.commit()
    return ok()


@bp.get("/rooms/<code>/messages")
@api_login_required
def room_messages(code):
    room = _room_by_code(code)
    if room is None:
        return api_error("Room not found", 404, "not_found")
    if current_user.id not in (room.white_id, room.black_id):
        return api_error("Forbidden", 403, "forbidden")
    rows = (
        ChatMessage.query.filter_by(room_id=room.id)
        .order_by(ChatMessage.id.desc())
        .limit(50)
        .all()
    )
    rows.reverse()
    names = {
        u.id: u.username
        for u in User.query.filter(User.id.in_({r.user_id for r in rows})).all()
    } if rows else {}
    return ok(
        messages=[
            {
                "id": r.id,
                "user": names.get(r.user_id, "?"),
                "body": r.body,
                "at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    )


# --------------------------------------------------------------------------
# Contact
# --------------------------------------------------------------------------
@bp.post("/contact")
@limiter.limit("5 per hour")
def contact():
    body = data()
    name = str(body.get("name") or "").strip()[:80]
    email = str(body.get("email") or "").strip().lower()
    message = str(body.get("message") or "").strip()[:2000]
    fields = {}
    if len(name) < 2:
        fields["name"] = "name_err"
    if not EMAIL_RE.match(email):
        fields["email"] = "email_err"
    if len(message) < 10:
        fields["message"] = "msg_err"
    if fields:
        return validation(fields)
    db.session.add(ContactMessage(name=name, email=email, body=message))
    db.session.commit()
    try:
        send_contact(name, email, message)
    except Exception:  # pragma: no cover - SMTP failures must not break the form
        pass
    return ok()
