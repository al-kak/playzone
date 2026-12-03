"""Server-authoritative realtime chess, matchmaking, presence and room chat."""

import secrets
import threading
from datetime import timedelta

import chess
from flask import request, session
from flask_socketio import emit, join_room, leave_room

from .extensions import db, socketio
from .models import ChatMessage, Room, User, utcnow
from .services import award_achievements, notify, record_result, refresh_challenges

_lock = threading.Lock()
_queue = []  # user ids waiting for a random opponent
_sids = {}  # sid -> user id

BANNED = {"fuck", "shit", "bitch", "asshole", "bastard", "slut", "whore"}


def _current_user():
    raw = session.get("_user_id")
    if not raw:
        return None
    try:
        user = db.session.get(User, int(raw))
    except (TypeError, ValueError):
        return None
    if user is None or not user.is_active:
        return None
    if session.get("sv") != user.session_version:
        return None
    return user


def _room(code):
    return Room.query.filter_by(code=str(code or "").upper()).first()


def _players(room):
    return [uid for uid in (room.white_id, room.black_id) if uid]


def _state(room, last=None):
    board = chess.Board(room.fen) if room.fen else chess.Board()
    return {
        "code": room.code,
        "fen": room.fen,
        "pgn": room.pgn,
        "status": room.status,
        "result": room.result,
        "turn": "w" if board.turn == chess.WHITE else "b",
        "check": board.is_check(),
        "last": last,
        "white": db.session.get(User, room.white_id).username if room.white_id else None,
        "black": db.session.get(User, room.black_id).username if room.black_id else None,
    }


def _finish(room, winner, reason):
    if room.status == "finished":
        return
    room.status = "finished"
    room.result = winner if winner == "draw" else f"{winner}_wins"
    room.updated_at = utcnow()
    users = [db.session.get(User, uid) for uid in _players(room)]
    for user, color in zip(users, ("w", "b")):
        if user is None:
            continue
        if winner == "draw":
            result, score = "draw", 10
        elif winner == color:
            result, score = "win", 30
        else:
            result, score = "loss", 5
        record_result(
            user,
            "chess",
            score,
            result,
            state={"room": room.code, "reason": reason, "fen": room.fen},
            mode="online",
            started_at=room.created_at,
            difficulty=3,
        )
        notify(
            user,
            "n_room_result",
            {"r": f"res_{result}", "c": room.code},
            kind="game",
            link=f"/multiplayer?room={room.code}",
        )
    db.session.commit()
    for user in users:
        if user is None:
            continue
        refresh_challenges(user)
        award_achievements(user)
    db.session.commit()
    socketio.emit("room:state", _state(room), to=room.code)


def register_events(io):
    @io.on("connect")
    def on_connect(auth=None):
        user = _current_user()
        if user is None:
            return False
        _sids[request.sid] = user.id
        user.last_seen_at = utcnow()
        db.session.commit()
        emit("presence", {"ok": True, "username": user.username})

    @io.on("disconnect")
    def on_disconnect():
        uid = _sids.pop(request.sid, None)
        with _lock:
            if uid in _queue:
                _queue.remove(uid)
        user = db.session.get(User, uid) if uid else None
        if user:
            user.last_seen_at = utcnow()
            db.session.commit()
        for room in Room.query.filter(
            Room.status == "active",
            (Room.white_id == uid) | (Room.black_id == uid),
        ).all():
            socketio.emit("room:opponent", {"online": False}, to=room.code)

    @io.on("room:join")
    def on_room_join(data):
        user = _current_user()
        if user is None:
            return
        room = _room((data or {}).get("code"))
        if room is None:
            emit("room:error", {"code": "not_found"})
            return
        if user.id not in (room.white_id, room.black_id):
            emit("room:error", {"code": "forbidden"})
            return
        join_room(room.code)
        emit("room:state", _state(room))
    @io.on("room:move")
    def on_room_move(data):
        user = _current_user()
        if user is None:
            return
        data = data or {}
        room = _room(data.get("code"))
        if room is None or room.status != "active":
            emit("room:error", {"code": "not_active"})
            return
        color = "w" if room.white_id == user.id else ("b" if room.black_id == user.id else None)
        if color is None:
            emit("room:error", {"code": "forbidden"})
            return
        board = chess.Board(room.fen)
        if (board.turn == chess.WHITE and color != "w") or (board.turn == chess.BLACK and color != "b"):
            emit("room:error", {"code": "not_your_turn"})
            return
        origin = str(data.get("from", ""))
        target = str(data.get("to", ""))
        promotion = str(data.get("promotion") or "q").lower()
        if promotion not in ("q", "r", "b", "n"):
            emit("room:error", {"code": "bad_move"})
            return
        uci = origin + target
        try:
            piece = board.piece_at(chess.parse_square(origin))
            if piece and piece.piece_type == chess.PAWN and chess.square_rank(
                chess.parse_square(target)
            ) in (0, 7):
                uci += promotion
            move = chess.Move.from_uci(uci)
        except ValueError:
            emit("room:error", {"code": "bad_move"})
            return
        if move not in board.legal_moves:
            emit("room:error", {"code": "illegal_move"})
            return
        san = board.san(move)
        board.push(move)
        room.fen = board.fen()
        room.pgn = (room.pgn + " " + san).strip()
        room.updated_at = utcnow()
        db.session.commit()
        socketio.emit("room:state", _state(room, last=move.uci()), to=room.code)

        if board.is_checkmate():
            _finish(room, "b" if board.turn == chess.WHITE else "w", "checkmate")
        elif board.is_stalemate():
            _finish(room, "draw", "stalemate")
        elif board.is_insufficient_material() or board.is_seventyfive_moves() or board.is_fivefold_repetition():
            _finish(room, "draw", "draw")

    @io.on("room:resign")
    def on_resign(data):
        user = _current_user()
        room = _room((data or {}).get("code"))
        if user is None or room is None or room.status != "active":
            return
        if user.id == room.white_id:
            _finish(room, "b", "resign")
        elif user.id == room.black_id:
            _finish(room, "w", "resign")

    @io.on("room:draw")
    def on_draw(data):
        user = _current_user()
        room = _room((data or {}).get("code"))
        if user is None or room is None or room.status != "active":
            return
        socketio.emit(
            "room:draw_offer",
            {"from": user.username},
            to=room.code,
            skip_sid=request.sid,
        )

    @io.on("room:draw_accept")
    def on_draw_accept(data):
        user = _current_user()
        room = _room((data or {}).get("code"))
        if user is None or room is None or room.status != "active":
            return
        _finish(room, "draw", "agreement")

    @io.on("room:chat")
    def on_chat(data):
        user = _current_user()
        data = data or {}
        room = _room(data.get("code"))
        if user is None or room is None or user.id not in _players(room):
            return
        body = str(data.get("body") or "").strip()[:300]
        if not body:
            return
        lowered = body.lower()
        if any(word in lowered.split() for word in BANNED):
            emit("room:error", {"code": "moderated"})
            return
        message = ChatMessage(room_id=room.id, user_id=user.id, body=body)
        db.session.add(message)
        db.session.commit()
        socketio.emit(
            "room:chat",
            {
                "user": user.username,
                "body": body,
                "at": message.created_at.isoformat(),
            },
            to=room.code,
        )

    @io.on("mm:join")
    def on_matchmaking_join():
        user = _current_user()
        if user is None:
            return
        with _lock:
            if user.id in _queue:
                return
            opponent_id = None
            for candidate in list(_queue):
                if candidate != user.id:
                    opponent_id = candidate
                    _queue.remove(candidate)
                    break
            if opponent_id is None:
                _queue.append(user.id)
        if opponent_id is None:
            emit("mm:waiting", {})
            return
        white_id, black_id = opponent_id, user.id
        room = Room(
            code="".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6)),
            host_id=white_id,
            white_id=white_id,
            black_id=black_id,
            status="active",
            is_public=True,
            fen=chess.STARTING_FEN,
        )
        db.session.add(room)
        db.session.commit()
        for uid in (white_id, black_id):
            for sid, mapped in list(_sids.items()):
                if mapped == uid:
                    socketio.emit("mm:matched", {"code": room.code}, to=sid)
        socketio.emit("room:state", _state(room), to=room.code)

    @io.on("mm:leave")
    def on_matchmaking_leave():
        user = _current_user()
        if user is None:
            return
        with _lock:
            if user.id in _queue:
                _queue.remove(user.id)
