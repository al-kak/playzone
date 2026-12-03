from datetime import timedelta

from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_user, logout_user
from flask_wtf.csrf import generate_csrf

from .extensions import db, limiter
from .mailer import send_reset, send_verification
from .models import AuthToken, User, utcnow
from .security import (
    EMAIL_RE,
    USERNAME_RE,
    api_error,
    hash_password,
    make_token,
    needs_rehash,
    normalize_email,
    password_error,
    token_hash,
    verify_password,
)
from .services import bootstrap, create_user, notify

bp = Blueprint("auth", __name__)

RESERVED = {"admin", "root", "system", "playzone", "support", "moderator", "staff"}


def issue_token(user, kind, hours):
    raw = make_token()
    db.session.add(
        AuthToken(
            user_id=user.id,
            kind=kind,
            token_hash=token_hash(raw),
            expires_at=utcnow() + timedelta(hours=hours),
        )
    )
    db.session.commit()
    return raw


def consume_token(raw, kind):
    if not raw:
        return None
    row = AuthToken.query.filter_by(token_hash=token_hash(raw), kind=kind).first()
    if row is None or row.used_at is not None:
        return None
    if row.expires_at < utcnow():
        return None
    row.used_at = utcnow()
    return row


def start_session_for(user):
    session.clear()
    session.permanent = True
    login_user(user)
    session["sv"] = user.session_version
    user.last_login_at = utcnow()
    user.last_seen_at = utcnow()


@bp.post("/api/v1/auth/register")
@limiter.limit("10 per hour")
def register():
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email"))
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    locale = data.get("locale") or g.locale

    fields = {}
    if not EMAIL_RE.match(email) or len(email) > 255:
        fields["email"] = "email_err"
    if not USERNAME_RE.match(username):
        fields["username"] = "name_err"
    elif username.lower() in RESERVED:
        fields["username"] = "name_taken"
    pw_problem = password_error(password)
    if pw_problem:
        fields["password"] = pw_problem
    if fields:
        return jsonify({"error": {"code": "validation", "fields": fields}}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": {"code": "validation", "fields": {"email": "email_taken"}}}), 409
    if User.query.filter(User.username.ilike(username)).first():
        return jsonify({"error": {"code": "validation", "fields": {"username": "name_taken"}}}), 409

    user = create_user(email, username, password, locale=locale)
    db.session.commit()
    start_session_for(user)
    db.session.commit()

    raw = issue_token(user, "verify", 24)
    sent, link = send_verification(user, raw)
    payload = {"ok": True, "state": bootstrap(user), "verification_sent": sent, "csrf": generate_csrf()}
    if not sent and current_app.config.get("EXPOSE_DEV_LINKS"):
        payload["dev_verify_link"] = link
    return payload, 201


@bp.post("/api/v1/auth/login")
@limiter.limit("20 per hour")
def login():
    data = request.get_json(silent=True) or {}
    ident = (data.get("email") or "").strip()
    password = data.get("password") or ""
    if not ident or not password:
        return api_error("Email and password are required", 400)

    user = User.query.filter(
        (User.email == ident.lower()) | (User.username.ilike(ident))
    ).first()
    if user is None or not verify_password(user.password_hash, password):
        return jsonify({"error": {"code": "bad_credentials", "message": "bad_credentials"}}), 401
    if user.status == "suspended":
        return jsonify({"error": {"code": "suspended", "message": "account_suspended"}}), 403
    if user.status != "active":
        return jsonify({"error": {"code": "bad_credentials", "message": "bad_credentials"}}), 401

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    start_session_for(user)
    db.session.commit()
    return {"ok": True, "state": bootstrap(user), "csrf": generate_csrf()}


@bp.post("/api/v1/auth/logout")
def logout():
    if current_user.is_authenticated:
        current_user.last_seen_at = utcnow()
        db.session.commit()
    logout_user()
    session.clear()
    return {"ok": True, "csrf": generate_csrf()}


@bp.post("/api/v1/auth/forgot")
@limiter.limit("5 per hour")
def forgot():
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email"))
    generic = {"ok": True}
    if not EMAIL_RE.match(email):
        return generic
    user = User.query.filter_by(email=email).first()
    if user and user.is_active:
        raw = issue_token(user, "reset", 1)
        sent, link = send_reset(user, raw)
        if not sent and current_app.config.get("EXPOSE_DEV_LINKS"):
            generic["dev_reset_link"] = link
    return generic


@bp.post("/api/v1/auth/verify/resend")
@limiter.limit("3 per hour")
def resend_verification():
    if not current_user.is_authenticated:
        return api_error("Authentication required", 401, "unauthorized")
    if current_user.email_verified:
        return {"ok": True, "already": True}
    raw = issue_token(current_user, "verify", 24)
    sent, link = send_verification(current_user, raw)
    payload = {"ok": True, "sent": sent}
    if not sent and current_app.config.get("EXPOSE_DEV_LINKS"):
        payload["dev_verify_link"] = link
    return payload


@bp.get("/verify/<token>")
def verify(token):
    row = consume_token(token, "verify")
    if row is None:
        return render_template("message.html", ok=False, message_key="verify_bad"), 400
    user = db.session.get(User, row.user_id)
    if user is None:
        return render_template("message.html", ok=False, message_key="verify_bad"), 400
    user.email_verified = True
    db.session.commit()
    return render_template("message.html", ok=True, message_key="verify_ok")


@bp.get("/reset/<token>")
def reset(token):
    row = AuthToken.query.filter_by(token_hash=token_hash(token), kind="reset").first()
    if row is None or row.used_at is not None or row.expires_at < utcnow():
        return render_template("message.html", ok=False, message_key="reset_bad"), 400
    return render_template("reset.html", token=token, error=None)


@bp.post("/reset/<token>")
@limiter.limit("10 per hour")
def reset_submit(token):
    password = request.form.get("password") or ""
    confirm = request.form.get("confirm") or ""
    problem = password_error(password)
    if problem:
        return render_template("reset.html", token=token, error=problem), 400
    if password != confirm:
        return render_template("reset.html", token=token, error="pw_mismatch"), 400
    row = consume_token(token, "reset")
    if row is None:
        return render_template("message.html", ok=False, message_key="reset_bad"), 400
    user = db.session.get(User, row.user_id)
    if user is None:
        return render_template("message.html", ok=False, message_key="reset_bad"), 400
    user.password_hash = hash_password(password)
    user.session_version += 1
    db.session.commit()
    notify(user, "n_pw_reset", kind="system")
    db.session.commit()
    return redirect(url_for("views.login", reset="1"))
