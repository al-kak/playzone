import hashlib
import logging
import os

from flask import Flask, g, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import BASE_DIR, get_config
from .extensions import csrf, db, limiter, login_manager, mail, migrate, socketio
from .i18n import load_translations, t
from .models import User, utcnow
from .security import wants_json


def asset_version():
    """Short hash of static files so deploys bust browser caches."""
    digest = hashlib.sha1()
    static_dir = BASE_DIR / "static"
    for path in sorted(static_dir.rglob("*")):
        if path.is_file():
            stat = path.stat()
            digest.update(
                f"{path.relative_to(static_dir)}:{int(stat.st_mtime)}:{stat.st_size}".encode()
            )
    return digest.hexdigest()[:10]


def create_app(config_object=None):
    app = Flask(
        __name__,
        static_folder=str(BASE_DIR / "static"),
        template_folder=str(BASE_DIR / "templates"),
    )
    app.config.from_object(config_object or get_config())
    app.config["ASSET_VERSION"] = asset_version()

    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "connect_args": {"check_same_thread": False},
            "pool_pre_ping": True,
        }

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    mail.init_app(app)
    migrate.init_app(app, db)
    socketio.init_app(
        app,
        async_mode=app.config["SOCKETIO_ASYNC_MODE"],
        manage_session=False,
        cors_allowed_origins=app.config.get("SOCKETIO_CORS_ORIGINS") or None,
    )

    if app.config.get("BEHIND_PROXY"):
        # Render/nginx terminate TLS; trust one hop of X-Forwarded-* headers.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    load_translations(app)
    app.jinja_env.globals["t"] = t

    from . import api, auth, views

    app.register_blueprint(views.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(api.bp)

    from .realtime import register_events

    register_events(socketio)
    register_cli(app)
    register_hooks(app)

    if (os.environ.get("FLASK_ENV") or "").lower() == "production" and not app.config.get(
        "TESTING"
    ):
        secret = app.config.get("SECRET_KEY") or ""
        weak = (
            secret.startswith("dev-")
            or secret.startswith("change-me")
            or secret.startswith("test-")
            or len(secret) < 32
        )
        if weak:
            raise RuntimeError(
                "SECRET_KEY must be a long random value in production "
                "(set it in the environment, e.g. `python -c \"import secrets;print(secrets.token_hex(32))\"`)."
            )
        if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
            logging.getLogger(__name__).warning(
                "Running production on SQLite: data is not durable on ephemeral hosts. "
                "Set DATABASE_URL to a PostgreSQL instance."
            )

    return app


@login_manager.user_loader
def load_user(user_id):
    try:
        user = db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None
    if user is None or not user.is_active:
        return None
    if session.get("sv") != user.session_version:
        return None
    return user


@login_manager.unauthorized_handler
def unauthorized():
    if wants_json():
        return jsonify({"error": {"code": "unauthorized", "message": "Authentication required"}}), 401
    return redirect(url_for("views.login", next=request.path))


def register_hooks(app):
    @app.before_request
    def set_locale():
        if current_user.is_authenticated:
            g.locale = current_user.locale
            now = utcnow()
            if not current_user.last_seen_at or (now - current_user.last_seen_at).total_seconds() > 60:
                current_user.last_seen_at = now
                db.session.commit()
        else:
            lang = request.cookies.get("pz_lang") or request.accept_languages.best_match(
                app.config["SUPPORTED_LOCALES"]
            )
            g.locale = lang if lang in app.config["SUPPORTED_LOCALES"] else "en"

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; "
            "script-src 'self' 'unsafe-inline'; connect-src 'self' ws: wss:; "
            "frame-ancestors 'none'; base-uri 'self'",
        )
        if request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        if request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.get("/healthz")
    def healthz():
        """Liveness/readiness probe used by the hosting platform."""
        healthy = True
        try:
            db.session.execute(db.text("SELECT 1"))
        except Exception:  # pragma: no cover - only on a broken database
            db.session.rollback()
            healthy = False
        return (
            jsonify(
                {
                    "status": "ok" if healthy else "degraded",
                    "database": healthy,
                    "version": app.config.get("ASSET_VERSION"),
                    "commit": (os.environ.get("RENDER_GIT_COMMIT") or "")[:7],
                }
            ),
            200 if healthy else 503,
        )

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": {"code": "not_found", "message": "Not found"}}), 404
        return render_template("error.html", code=404, title_key="nf_title", text_key="nf_text"), 404

    @app.errorhandler(403)
    def forbidden(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": {"code": "forbidden", "message": "Forbidden"}}), 403
        return render_template("error.html", code=403, title_key="err_403", text_key="err_403_text"), 403

    @app.errorhandler(429)
    def rate_limited(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": {"code": "rate_limited", "message": "Too many requests"}}), 429
        return render_template("error.html", code=429, title_key="err_429", text_key="err_429_text"), 429

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        logging.getLogger(__name__).exception("unhandled error")
        if request.path.startswith("/api/"):
            return jsonify({"error": {"code": "server_error", "message": "Server error"}}), 500
        return render_template("error.html", code=500, title_key="err_500", text_key="err_500_text"), 500


def register_cli(app):
    import click

    @app.cli.command("init-db")
    def init_db_command():
        """Production bootstrap: apply migrations, seed content, create admin."""
        from flask_migrate import upgrade as run_upgrade

        from .seed import ensure_admin, seed_all

        versions = BASE_DIR / "migrations" / "versions"
        if versions.exists() and any(versions.glob("*.py")):
            run_upgrade()
            click.echo("Migrations applied.")
        else:
            db.create_all()
            click.echo("Schema created (no migrations found).")
        seed_all()
        admin = ensure_admin(app)
        click.echo("Init complete." + (f" Admin: {admin.email}" if admin else ""))

    @app.cli.command("seed")
    def seed_command():
        """Create tables (if needed) and load games, achievements and quiz data."""
        from .seed import ensure_admin, seed_all

        db.create_all()
        seed_all()
        admin = ensure_admin(app)
        click.echo("Seed complete." + (f" Admin: {admin.email}" if admin else ""))

    @app.cli.command("create-admin")
    @click.argument("email")
    @click.option("--username", default="admin")
    @click.password_option()
    def create_admin(email, username, password):
        """Create or promote an administrator account."""
        from .security import hash_password

        user = User.query.filter_by(email=email.lower()).first()
        if user is None:
            user = User(
                email=email.lower(),
                username=username,
                password_hash=hash_password(password),
                role="admin",
                email_verified=True,
            )
            db.session.add(user)
        else:
            user.role = "admin"
            user.status = "active"
            user.password_hash = hash_password(password)
        db.session.commit()
        click.echo(f"Administrator ready: {user.email}")

    @app.cli.command("reset-db")
    @click.confirmation_option(prompt="Drop all data?")
    def reset_db():
        """Drop and recreate every table."""
        db.drop_all()
        db.create_all()
        click.echo("Database reset. Run `flask seed` next.")
