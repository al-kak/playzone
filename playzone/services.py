from datetime import datetime, timedelta

from sqlalchemy import case, func

from .extensions import db
from .games import finish as finish_game
from .models import (
    Achievement,
    Challenge,
    ChallengeProgress,
    Favorite,
    GameSession,
    Notification,
    User,
    UserAchievement,
    utcnow,
)
from .security import hash_password

MAX_SESSION_SCORE = 100000


def day_key(moment=None):
    return (moment or utcnow()).strftime("%Y-%m-%d")


def week_key(moment=None):
    iso = (moment or utcnow()).isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def month_key(moment=None):
    return (moment or utcnow()).strftime("%Y-%m")


def period_key(period):
    return {"daily": day_key, "weekly": week_key, "monthly": month_key}.get(period, day_key)()


def period_start(period, moment=None):
    now = moment or utcnow()
    if period == "daily":
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "weekly":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return start - timedelta(days=start.weekday())
    if period == "monthly":
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return now - timedelta(days=3650)


def level_for(xp):
    return max(1, 1 + int(xp) // 200)


def notify(user, key, params=None, kind="system", link=None):
    db.session.add(
        Notification(
            user_id=user.id,
            kind=kind,
            key=key,
            params=params or {},
            link=link,
        )
    )


def session_metrics(user_id, since=None):
    query = db.session.query(
        GameSession.game_slug,
        GameSession.score,
        GameSession.result,
    ).filter(
        GameSession.user_id == user_id,
        GameSession.status == "finished",
        GameSession.validated.is_(True),
    )
    if since is not None:
        query = query.filter(GameSession.finished_at >= since)
    metrics = {
        "games": 0,
        "wins": 0,
        "points": 0,
        "distinct_games": 0,
        "quiz_wins": 0,
        "word_wins": 0,
        "chess_wins": 0,
        "memory_wins": 0,
        "2048_wins": 0,
    }
    slugs = set()
    for slug, score, result in query.all():
        metrics["games"] += 1
        metrics["points"] += int(score or 0)
        slugs.add(slug)
        if result == "win":
            metrics["wins"] += 1
            metrics[f"{slug}_wins"] = metrics.get(f"{slug}_wins", 0) + 1
    metrics["distinct_games"] = len(slugs)
    return metrics


def metric_value(user, metric):
    if metric == "games":
        return user.games_played
    if metric == "wins":
        return user.wins
    if metric == "points":
        return user.points
    if metric == "level":
        return user.level
    if metric == "favorites":
        return Favorite.query.filter_by(user_id=user.id).count()
    if metric == "daily_done":
        return ChallengeProgress.query.filter(
            ChallengeProgress.user_id == user.id,
            ChallengeProgress.completed_at.isnot(None),
        ).count()
    if metric == "distinct_games":
        return session_metrics(user.id)["distinct_games"]
    if metric.endswith("_wins"):
        slug = metric[: -len("_wins")]
        return (
            GameSession.query.filter_by(
                user_id=user.id, game_slug=slug, status="finished", validated=True, result="win"
            ).count()
        )
    return 0


def award_achievements(user):
    unlocked = {row.achievement_slug for row in UserAchievement.query.filter_by(user_id=user.id)}
    gained = []
    for ach in Achievement.query.order_by(Achievement.sort).all():
        if ach.slug in unlocked:
            continue
        if metric_value(user, ach.metric) >= ach.goal:
            db.session.add(UserAchievement(user_id=user.id, achievement_slug=ach.slug))
            user.points += ach.points
            user.xp += ach.points
            user.level = level_for(user.xp)
            notify(
                user,
                "n_ach",
                {"x": f"{ach.slug}n"},
                kind="achievement",
                link="/achievements",
            )
            gained.append(ach.slug)
    return gained


def refresh_challenges(user, period=None):
    """Recompute progress for the user's current daily/weekly challenges."""
    metrics = {}
    completed = []
    challenges = Challenge.query
    if period:
        challenges = challenges.filter_by(period=period)
    for ch in challenges.order_by(Challenge.sort).all():
        key = period_key(ch.period)
        if ch.period not in metrics:
            metrics[ch.period] = session_metrics(user.id, period_start(ch.period))
        value = metrics[ch.period].get(ch.metric, 0)
        row = ChallengeProgress.query.filter_by(
            user_id=user.id, challenge_slug=ch.slug, period_key=key
        ).first()
        if row is None:
            row = ChallengeProgress(
                user_id=user.id, challenge_slug=ch.slug, period_key=key, value=0
            )
            db.session.add(row)
        row.value = value
        if value >= ch.goal and row.completed_at is None:
            row.completed_at = utcnow()
            user.points += ch.reward
            user.xp += ch.reward
            user.level = level_for(user.xp)
            notify(
                user,
                "n_ch",
                {"x": f"{ch.slug}n", "r": ch.reward},
                kind="challenge",
                link="/challenges",
            )
            completed.append(ch.slug)
    return completed


def finish_session(session, data):
    if session.status != "active":
        raise ValueError("session_closed")
    from flask import current_app

    elapsed = (utcnow() - session.started_at).total_seconds() if session.started_at else 0
    if elapsed < current_app.config.get("SESSION_MIN_SECONDS", 1):
        raise ValueError("too_fast")
    if elapsed > 24 * 3600:
        raise ValueError("too_slow")

    outcome = finish_game(session, data or {})
    score = int(outcome.get("score", 0) or 0)
    if score < 0 or score > MAX_SESSION_SCORE:
        raise ValueError("bad_score")

    session.score = score
    session.result = outcome.get("result", "loss")
    session.status = "finished"
    session.finished_at = utcnow()
    session.validated = True
    session.state = dict(session.state or {})

    user = db.session.get(User, session.user_id)
    user.points += score
    user.games_played += 1
    if session.result == "win":
        user.wins += 1
    user.xp += score
    user.level = level_for(user.xp)

    db.session.commit()

    refresh_challenges(user)
    award_achievements(user)
    refresh_challenges(user)
    db.session.commit()

    return {
        "score": session.score,
        "result": session.result,
        "points": user.points,
        "payload": outcome.get("payload", {}),
    }


def user_rank(user):
    better = User.query.filter(
        User.status == "active", User.points > user.points
    ).count()
    return better + 1


def leaderboard(scope="global", game=None, page=1, per_page=25):
    page = max(1, int(page or 1))
    per_page = min(100, max(5, int(per_page or 25)))
    offset = (page - 1) * per_page

    if scope in ("weekly", "monthly"):
        since = period_start(scope)
        query = (
            db.session.query(
                User.id,
                User.username,
                User.level,
                User.last_seen_at,
                func.coalesce(func.sum(GameSession.score), 0).label("points"),
                func.count(GameSession.id).label("games"),
                func.coalesce(
                    func.sum(case((GameSession.result == "win", 1), else_=0)), 0
                ).label("wins"),
            )
            .join(GameSession, GameSession.user_id == User.id)
            .filter(
                User.status == "active",
                GameSession.status == "finished",
                GameSession.validated.is_(True),
                GameSession.finished_at >= since,
            )
        )
        if game:
            query = query.filter(GameSession.game_slug == game)
        query = query.group_by(User.id).order_by(
            db.desc("points"), db.desc("wins"), User.username
        )
        total = query.count()
        rows = query.offset(offset).limit(per_page).all()
    else:
        query = db.session.query(
            User.id,
            User.username,
            User.level,
            User.last_seen_at,
            User.points.label("points"),
            User.games_played.label("games"),
            User.wins.label("wins"),
        ).filter(User.status == "active")
        if game:
            sub = (
                db.session.query(
                    GameSession.user_id,
                    func.sum(GameSession.score).label("pts"),
                    func.count(GameSession.id).label("cnt"),
                    func.sum(case((GameSession.result == "win", 1), else_=0)).label("w"),
                )
                .filter(
                    GameSession.game_slug == game,
                    GameSession.status == "finished",
                    GameSession.validated.is_(True),
                )
                .group_by(GameSession.user_id)
                .subquery()
            )
            query = query.join(sub, sub.c.user_id == User.id).with_entities(
                User.id,
                User.username,
                User.level,
                User.last_seen_at,
                sub.c.pts.label("points"),
                sub.c.cnt.label("games"),
                sub.c.w.label("wins"),
            )
        query = query.order_by(db.desc("points"), db.desc("wins"), User.username)
        total = query.count()
        rows = query.offset(offset).limit(per_page).all()

    now = utcnow()
    entries = []
    for index, row in enumerate(rows):
        entries.append(
            {
                "rank": offset + index + 1,
                "username": row.username,
                "points": int(row.points or 0),
                "games": int(row.games or 0),
                "wins": int(row.wins or 0),
                "level": row.level,
                "online": bool(
                    row.last_seen_at and (now - row.last_seen_at).total_seconds() < 120
                ),
            }
        )
    return {
        "scope": scope,
        "game": game,
        "page": page,
        "per_page": per_page,
        "total": total,
        "entries": entries,
    }


def bootstrap(user):
    unlocked = {
        row.achievement_slug: row.unlocked_at
        for row in UserAchievement.query.filter_by(user_id=user.id).all()
    }
    achievements = []
    for ach in Achievement.query.order_by(Achievement.sort).all():
        achievements.append(
            {
                "slug": ach.slug,
                "metric": ach.metric,
                "goal": ach.goal,
                "points": ach.points,
                "icon": ach.icon,
                "value": min(metric_value(user, ach.metric), ach.goal),
                "unlocked": ach.slug in unlocked,
            }
        )

    challenge_rows = []
    for ch in Challenge.query.order_by(Challenge.sort).all():
        key = period_key(ch.period)
        row = ChallengeProgress.query.filter_by(
            user_id=user.id, challenge_slug=ch.slug, period_key=key
        ).first()
        challenge_rows.append(
            {
                "slug": ch.slug,
                "period": ch.period,
                "metric": ch.metric,
                "goal": ch.goal,
                "reward": ch.reward,
                "game": ch.game_slug,
                "value": min(int(row.value if row else 0), ch.goal),
                "completed": bool(row and row.completed_at),
            }
        )

    notes = (
        Notification.query.filter_by(user_id=user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    activity = (
        GameSession.query.filter_by(user_id=user.id, status="finished", validated=True)
        .order_by(GameSession.finished_at.desc())
        .limit(10)
        .all()
    )
    daily = session_metrics(user.id, period_start("daily"))
    weekly = session_metrics(user.id, period_start("weekly"))

    return {
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "verified": user.email_verified,
            "bio": user.bio,
            "locale": user.locale,
            "theme": user.theme,
            "sound": user.sound,
            "level": user.level,
            "xp": user.xp,
        },
        "stats": {
            "points": user.points,
            "played": user.games_played,
            "wins": user.wins,
            "rank": user_rank(user),
            "level": user.level,
            "xp": user.xp,
        },
        "favorites": [f.game_slug for f in user.favorites],
        "achievements": achievements,
        "challenges": challenge_rows,
        "notifications": [
            {
                "id": n.id,
                "kind": n.kind,
                "key": n.key,
                "params": n.params or {},
                "link": n.link,
                "read": n.read_at is not None,
                "at": n.created_at.isoformat(),
            }
            for n in notes
        ],
        "activity": [
            {
                "game": s.game_slug,
                "score": s.score,
                "result": s.result,
                "at": s.finished_at.isoformat() if s.finished_at else None,
            }
            for s in activity
        ],
        "daily": {
            "played": daily["games"],
            "wins": daily["wins"],
            "points": daily["points"],
            "done": [c["slug"] for c in challenge_rows if c["period"] == "daily" and c["completed"]],
        },
        "weekly": {"pts": weekly["points"], "games": weekly["games"]},
        "unread": sum(1 for n in notes if n.read_at is None),
    }


def record_result(user, game_slug, score, result, state=None, mode="online", started_at=None, difficulty=3):
    """Persist a server-authoritative result (used by online multiplayer)."""
    from uuid import uuid4

    session = GameSession(
        uuid=str(uuid4()),
        user_id=user.id,
        game_slug=game_slug,
        mode=mode,
        difficulty=difficulty,
        seed=0,
        state=state or {},
        score=int(score),
        status="finished",
        result=result,
        validated=True,
        started_at=started_at or utcnow(),
        finished_at=utcnow(),
    )
    db.session.add(session)
    user.points += int(score)
    user.games_played += 1
    if result == "win":
        user.wins += 1
    user.xp += int(score)
    user.level = level_for(user.xp)
    return session


def create_user(email, username, password, locale="en"):
    user = User(
        email=email.strip().lower(),
        username=username.strip(),
        password_hash=hash_password(password),
        locale=locale if locale in ("en", "fr", "ar") else "en",
    )
    db.session.add(user)
    db.session.flush()
    notify(user, "n_welcome", kind="system", link="/explore")
    return user
