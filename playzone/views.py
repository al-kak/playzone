from datetime import timedelta

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy import func, or_
from sqlalchemy import case as sql_case

from .extensions import db, limiter
from .i18n import t, translations
from .mailer import send_contact
from .models import (
    Achievement,
    ContactMessage,
    Game,
    GameSession,
    QuizQuestion,
    Report,
    Room,
    User,
    UserAchievement,
    utcnow,
)
from .security import EMAIL_RE, admin_required, hash_password
from .services import bootstrap, leaderboard, period_start, user_rank

bp = Blueprint("views", __name__)

GAME_SLUGS = ("quiz", "memory", "2048", "chess", "word")


def guest_state():
    return {
        "user": None,
        "stats": {"points": 0, "played": 0, "wins": 0, "rank": 0, "level": 1, "xp": 0},
        "favorites": [],
        "achievements": [],
        "challenges": [],
        "notifications": [],
        "activity": [],
        "daily": {"played": 0, "wins": 0, "points": 0, "done": []},
        "weekly": {"pts": 0, "games": 0},
        "unread": 0,
    }


def boot_payload():
    state = bootstrap(current_user) if current_user.is_authenticated else guest_state()
    games = Game.query.filter_by(enabled=True).order_by(Game.sort).all()
    return {
        "state": state,
        "csrf": generate_csrf(),
        "locale": getattr(g, "locale", "en"),
        "games": [
            {
                "slug": game.slug,
                "category": game.category,
                "difficulty": game.difficulty,
                "time": game.time_min,
            }
            for game in games
        ],
        "config": {"mail": bool(current_app.config.get("MAIL_SERVER"))},
    }


def render_page(page, gid="", status=200):
    return render_template("page.html", page=page, gid=gid, boot=boot_payload()), status


@bp.get("/i18n/<locale>.json")
def i18n(locale):
    if locale not in ("en", "fr", "ar"):
        abort(404)
    response = jsonify(translations().get(locale, {}))
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response


@bp.get("/")
def home():
    return render_page("home")


@bp.get("/explore")
def explore():
    return render_page("explore")


@bp.get("/game/<gid>")
def game(gid):
    if gid not in GAME_SLUGS or db.session.get(Game, gid) is None:
        abort(404)
    return render_page("game", gid)


@bp.get("/play/<gid>")
def play(gid):
    if gid not in GAME_SLUGS or db.session.get(Game, gid) is None:
        abort(404)
    return render_page("play", gid)


@bp.get("/leaderboard")
def leaderboard_page():
    return render_page("leaderboard")


@bp.get("/challenges")
def challenges_page():
    return render_page("challenges")


@bp.get("/profile")
def profile():
    return render_page("profile")


@bp.get("/achievements")
def achievements_page():
    return render_page("achievements")


@bp.get("/notifications")
def notifications_page():
    return render_page("notifications")


@bp.get("/settings")
def settings_page():
    return render_page("settings")


@bp.get("/friends")
def friends_page():
    return render_page("friends")


@bp.get("/multiplayer")
def multiplayer_page():
    return render_page("multiplayer")


@bp.get("/player/<username>")
def player_page(username):
    if User.query.filter(User.username.ilike(username), User.status == "active").first() is None:
        abort(404)
    return render_page("player")


@bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))
    return render_page("login")


@bp.get("/register")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))
    return render_page("register")


@bp.get("/forgot")
def forgot():
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))
    return render_page("forgot")


@bp.get("/about")
def about():
    return render_template("legal.html", page="about", boot=boot_payload())


@bp.get("/help")
def help_page():
    return render_template("legal.html", page="help", boot=boot_payload())


@bp.get("/privacy")
def privacy():
    return render_template("legal.html", page="privacy", boot=boot_payload())


@bp.get("/terms")
def terms():
    return render_template("legal.html", page="terms", boot=boot_payload())


@bp.route("/contact", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def contact():
    error = None
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()[:80]
        email = (request.form.get("email") or "").strip().lower()
        message = (request.form.get("message") or "").strip()[:2000]
        if len(name) < 2:
            error = "name_err"
        elif not EMAIL_RE.match(email):
            error = "email_err"
        elif len(message) < 10:
            error = "msg_err"
        else:
            db.session.add(ContactMessage(name=name, email=email, body=message))
            db.session.commit()
            try:
                send_contact(name, email, message)
            except Exception:  # pragma: no cover
                pass
            flash(t("contact_ok"), "ok")
            return redirect(url_for("views.contact"))
    return render_template("contact.html", error=error, boot=boot_payload())


# --------------------------------------------------------------------------
# Admin
# --------------------------------------------------------------------------
def _admin_guard():
    if not current_user.is_authenticated:
        return redirect(url_for("views.login", next=request.path))
    if not current_user.is_admin:
        abort(403)
    return None


@bp.get("/admin")
def admin_home():
    guard = _admin_guard()
    if guard:
        return guard
    today = period_start("daily")
    week = period_start("weekly")
    stats = {
        "users": User.query.filter_by(status="active").count(),
        "suspended": User.query.filter_by(status="suspended").count(),
        "new_week": User.query.filter(User.created_at >= week).count(),
        "sessions_today": GameSession.query.filter(
            GameSession.status == "finished", GameSession.finished_at >= today
        ).count(),
        "points_today": db.session.query(
            func.coalesce(func.sum(GameSession.score), 0)
        ).filter(GameSession.status == "finished", GameSession.finished_at >= today).scalar(),
        "open_reports": Report.query.filter_by(status="open").count(),
        "active_rooms": Room.query.filter(Room.status.in_(("waiting", "active"))).count(),
        "questions": QuizQuestion.query.filter_by(active=True).count(),
    }
    per_game = (
        db.session.query(
            GameSession.game_slug,
            func.count(GameSession.id),
            func.coalesce(func.sum(GameSession.score), 0),
        )
        .filter(GameSession.status == "finished")
        .group_by(GameSession.game_slug)
        .all()
    )
    recent_users = User.query.order_by(User.created_at.desc()).limit(8).all()
    reports = Report.query.filter_by(status="open").order_by(Report.created_at.desc()).limit(8).all()
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        per_game=per_game,
        recent_users=recent_users,
        reports=reports,
        boot=boot_payload(),
    )


@bp.get("/admin/users")
def admin_users():
    guard = _admin_guard()
    if guard:
        return guard
    query = User.query
    q = (request.args.get("q") or "").strip()
    if q:
        query = query.filter(
            or_(User.username.ilike(f"%{q}%"), User.email.ilike(f"%{q}%"))
        )
    status = request.args.get("status")
    if status in ("active", "suspended", "deleted"):
        query = query.filter_by(status=status)
    page = max(1, request.args.get("page", 1, type=int))
    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template(
        "admin/users.html", pagination=pagination, q=q, status=status, boot=boot_payload()
    )


@bp.post("/admin/users/<int:user_id>/status")
def admin_user_status(user_id):
    guard = _admin_guard()
    if guard:
        return guard
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    action = request.form.get("action")
    if action == "suspend" and not user.is_admin:
        user.status = "suspended"
        user.session_version += 1
    elif action == "activate":
        user.status = "active"
    elif action == "promote" and user.role != "admin":
        user.role = "admin"
    elif action == "demote" and user.id != current_user.id:
        user.role = "user"
    db.session.commit()
    flash(t("admin_saved"), "ok")
    return redirect(request.referrer or url_for("views.admin_users"))


@bp.get("/admin/questions")
def admin_questions():
    guard = _admin_guard()
    if guard:
        return guard
    locale = request.args.get("locale") or "en"
    if locale not in ("en", "fr", "ar"):
        locale = "en"
    page = max(1, request.args.get("page", 1, type=int))
    pagination = (
        QuizQuestion.query.filter_by(locale=locale)
        .order_by(QuizQuestion.id.desc())
        .paginate(page=page, per_page=20, error_out=False)
    )
    return render_template(
        "admin/questions.html", pagination=pagination, locale=locale, boot=boot_payload()
    )


@bp.post("/admin/questions")
def admin_question_add():
    guard = _admin_guard()
    if guard:
        return guard
    locale = request.form.get("locale") or "en"
    prompt = (request.form.get("prompt") or "").strip()
    options = [
        (request.form.get(f"option{i}") or "").strip() for i in range(1, 5)
    ]
    explanation = (request.form.get("explanation") or "").strip()
    try:
        answer = int(request.form.get("answer", 0))
        difficulty = min(3, max(1, int(request.form.get("difficulty", 1))))
    except ValueError:
        answer, difficulty = 0, 1
    if locale not in ("en", "fr", "ar") or len(prompt) < 5 or any(not o for o in options):
        flash(t("admin_invalid"), "bad")
    elif not 0 <= answer < 4:
        flash(t("admin_invalid"), "bad")
    else:
        db.session.add(
            QuizQuestion(
                locale=locale,
                category=(request.form.get("category") or "general")[:24],
                difficulty=difficulty,
                prompt=prompt[:300],
                options=options,
                answer=answer,
                explanation=explanation[:400],
            )
        )
        db.session.commit()
        flash(t("admin_saved"), "ok")
    return redirect(url_for("views.admin_questions", locale=locale))


@bp.post("/admin/questions/<int:question_id>/delete")
def admin_question_delete(question_id):
    guard = _admin_guard()
    if guard:
        return guard
    question = db.session.get(QuizQuestion, question_id)
    if question:
        db.session.delete(question)
        db.session.commit()
        flash(t("admin_saved"), "ok")
    return redirect(request.referrer or url_for("views.admin_questions"))


@bp.get("/admin/reports")
def admin_reports():
    guard = _admin_guard()
    if guard:
        return guard
    status = request.args.get("status", "open")
    if status not in ("open", "resolved", "all"):
        status = "open"
    query = Report.query
    if status != "all":
        query = query.filter_by(status=status)
    reports = query.order_by(Report.created_at.desc()).limit(100).all()
    reporters = {
        u.id: u.username
        for u in User.query.filter(
            User.id.in_({r.reporter_id for r in reports})
        ).all()
    } if reports else {}
    return render_template(
        "admin/reports.html",
        reports=reports,
        reporters=reporters,
        status=status,
        boot=boot_payload(),
    )


@bp.post("/admin/reports/<int:report_id>/resolve")
def admin_report_resolve(report_id):
    guard = _admin_guard()
    if guard:
        return guard
    report = db.session.get(Report, report_id)
    if report:
        report.status = "resolved"
        report.resolved_at = utcnow()
        db.session.commit()
        flash(t("admin_saved"), "ok")
    return redirect(request.referrer or url_for("views.admin_reports"))


@bp.get("/admin/leaderboard")
def admin_leaderboard():
    guard = _admin_guard()
    if guard:
        return guard
    return render_template(
        "admin/leaderboard.html",
        board=leaderboard(scope="global", per_page=50),
        boot=boot_payload(),
    )
