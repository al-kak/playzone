import hashlib
import re
import secrets
from functools import wraps

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from flask import jsonify, request
from flask_login import current_user

_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
MIN_PASSWORD = 8


def hash_password(password):
    return _ph.hash(password)


def verify_password(password_hash, password):
    try:
        return _ph.verify(password_hash, password)
    except (VerificationError, InvalidHashError, ValueError):
        return False


def needs_rehash(password_hash):
    try:
        return _ph.check_needs_rehash(password_hash)
    except (InvalidHashError, ValueError):
        return True


def password_error(password):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD:
        return "pw_err"
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "pw_err_strong"
    if len(password) > 128:
        return "pw_err"
    return None


def normalize_email(email):
    return (email or "").strip().lower()


def make_token():
    return secrets.token_urlsafe(32)


def token_hash(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def api_error(message, status=400, code="bad_request"):
    return jsonify({"error": {"code": code, "message": message}}), status


def api_login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return api_error("Authentication required", 401, "unauthorized")
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return api_error("Authentication required", 401, "unauthorized")
        if not current_user.is_admin:
            return api_error("Administrator access required", 403, "forbidden")
        return fn(*args, **kwargs)

    return wrapper


def wants_json():
    if request.path.startswith("/api/"):
        return True
    return request.accept_mimetypes["application/json"] > request.accept_mimetypes["text/html"]


def client_ip():
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"
