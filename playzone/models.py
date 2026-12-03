from datetime import datetime, timezone

from flask_login import UserMixin

from .extensions import db


def utcnow():
    """Naive UTC timestamp (SQLite-friendly, timezone-consistent)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    username = db.Column(db.String(32), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(16), nullable=False, default="user")
    status = db.Column(db.String(16), nullable=False, default="active")
    locale = db.Column(db.String(5), nullable=False, default="en")
    theme = db.Column(db.String(8), nullable=False, default="dark")
    sound = db.Column(db.Boolean, nullable=False, default=True)
    bio = db.Column(db.String(280), nullable=False, default="")
    points = db.Column(db.Integer, nullable=False, default=0)
    games_played = db.Column(db.Integer, nullable=False, default=0)
    wins = db.Column(db.Integer, nullable=False, default=0)
    xp = db.Column(db.Integer, nullable=False, default=0)
    level = db.Column(db.Integer, nullable=False, default=1)
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    session_version = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_login_at = db.Column(db.DateTime)
    last_seen_at = db.Column(db.DateTime)

    favorites = db.relationship(
        "Favorite", backref="user", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def is_active(self):
        return self.status == "active"

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def display_name(self):
        return self.username

    def to_public(self):
        return {
            "username": self.username,
            "points": self.points,
            "games": self.games_played,
            "wins": self.wins,
            "level": self.level,
            "xp": self.xp,
            "online": bool(
                self.last_seen_at and (utcnow() - self.last_seen_at).total_seconds() < 120
            ),
        }


class Game(db.Model):
    __tablename__ = "games"

    slug = db.Column(db.String(24), primary_key=True)
    category = db.Column(db.String(16), nullable=False)
    difficulty = db.Column(db.Integer, nullable=False, default=1)
    time_min = db.Column(db.Integer, nullable=False, default=5)
    sort = db.Column(db.Integer, nullable=False, default=0)
    enabled = db.Column(db.Boolean, nullable=False, default=True)


class GameSession(db.Model):
    __tablename__ = "game_sessions"
    __table_args__ = (
        db.Index("ix_sessions_user_finished", "user_id", "finished_at"),
        db.Index("ix_sessions_game_finished", "game_slug", "finished_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    game_slug = db.Column(db.String(24), db.ForeignKey("games.slug"), nullable=False)
    mode = db.Column(db.String(16), nullable=False, default="solo")
    difficulty = db.Column(db.Integer, nullable=False, default=1)
    seed = db.Column(db.Integer, nullable=False, default=0)
    state = db.Column(db.JSON, nullable=False, default=dict)
    score = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(16), nullable=False, default="active")
    result = db.Column(db.String(8))
    validated = db.Column(db.Boolean, nullable=False, default=False)
    client_meta = db.Column(db.JSON)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    finished_at = db.Column(db.DateTime)


class GameEvent(db.Model):
    __tablename__ = "game_events"
    __table_args__ = (db.UniqueConstraint("session_id", "seq"),)

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer, db.ForeignKey("game_sessions.id"), nullable=False, index=True
    )
    seq = db.Column(db.Integer, nullable=False)
    type = db.Column(db.String(24), nullable=False)
    payload = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Favorite(db.Model):
    __tablename__ = "favorites"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    game_slug = db.Column(db.String(24), db.ForeignKey("games.slug"), primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Achievement(db.Model):
    __tablename__ = "achievements"

    slug = db.Column(db.String(32), primary_key=True)
    metric = db.Column(db.String(32), nullable=False)
    goal = db.Column(db.Integer, nullable=False)
    points = db.Column(db.Integer, nullable=False, default=0)
    icon = db.Column(db.String(24), nullable=False, default="medal")
    sort = db.Column(db.Integer, nullable=False, default=0)


class UserAchievement(db.Model):
    __tablename__ = "user_achievements"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    achievement_slug = db.Column(
        db.String(32), db.ForeignKey("achievements.slug"), primary_key=True
    )
    unlocked_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Challenge(db.Model):
    __tablename__ = "challenges"

    slug = db.Column(db.String(32), primary_key=True)
    period = db.Column(db.String(8), nullable=False, default="daily")
    metric = db.Column(db.String(32), nullable=False)
    goal = db.Column(db.Integer, nullable=False)
    reward = db.Column(db.Integer, nullable=False, default=0)
    game_slug = db.Column(db.String(24), db.ForeignKey("games.slug"))
    sort = db.Column(db.Integer, nullable=False, default=0)


class ChallengeProgress(db.Model):
    __tablename__ = "challenge_progress"
    __table_args__ = (
        db.UniqueConstraint("user_id", "challenge_slug", "period_key"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    challenge_slug = db.Column(
        db.String(32), db.ForeignKey("challenges.slug"), nullable=False
    )
    period_key = db.Column(db.String(16), nullable=False)
    value = db.Column(db.Integer, nullable=False, default=0)
    completed_at = db.Column(db.DateTime)


class Notification(db.Model):
    __tablename__ = "notifications"
    __table_args__ = (db.Index("ix_notifications_user_created", "user_id", "created_at"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    kind = db.Column(db.String(24), nullable=False, default="system")
    key = db.Column(db.String(48), nullable=False)
    params = db.Column(db.JSON, nullable=False, default=dict)
    link = db.Column(db.String(120))
    read_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Friendship(db.Model):
    __tablename__ = "friendships"
    __table_args__ = (db.UniqueConstraint("user_a", "user_b"),)

    id = db.Column(db.Integer, primary_key=True)
    user_a = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    user_b = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    status = db.Column(db.String(12), nullable=False, default="pending")
    requested_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    accepted_at = db.Column(db.DateTime)


class Block(db.Model):
    __tablename__ = "blocks"
    __table_args__ = (db.UniqueConstraint("blocker_id", "blocked_id"),)

    id = db.Column(db.Integer, primary_key=True)
    blocker_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    blocked_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    target_type = db.Column(db.String(16), nullable=False)
    target_id = db.Column(db.String(64), nullable=False)
    reason = db.Column(db.String(32), nullable=False)
    details = db.Column(db.String(500), nullable=False, default="")
    status = db.Column(db.String(12), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    resolved_at = db.Column(db.DateTime)


class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"

    id = db.Column(db.Integer, primary_key=True)
    locale = db.Column(db.String(5), nullable=False, index=True)
    category = db.Column(db.String(24), nullable=False, default="general")
    difficulty = db.Column(db.Integer, nullable=False, default=1)
    prompt = db.Column(db.String(300), nullable=False)
    options = db.Column(db.JSON, nullable=False)
    answer = db.Column(db.Integer, nullable=False)
    explanation = db.Column(db.String(400), nullable=False, default="")
    active = db.Column(db.Boolean, nullable=False, default=True)


class Room(db.Model):
    __tablename__ = "rooms"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(8), unique=True, nullable=False, index=True)
    host_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    game_slug = db.Column(db.String(24), nullable=False, default="chess")
    white_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    black_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(db.String(12), nullable=False, default="waiting")
    is_public = db.Column(db.Boolean, nullable=False, default=True)
    fen = db.Column(db.String(120), nullable=False, default="")
    pgn = db.Column(db.Text, nullable=False, default="")
    result = db.Column(db.String(16))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey("rooms.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class AuthToken(db.Model):
    __tablename__ = "auth_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    kind = db.Column(db.String(16), nullable=False)  # verify | reset
    token_hash = db.Column(db.String(64), nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_log"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(48), nullable=False)
    target = db.Column(db.String(80))
    meta = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ContactMessage(db.Model):
    __tablename__ = "contact_messages"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    body = db.Column(db.String(2000), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    handled = db.Column(db.Boolean, nullable=False, default=False)
