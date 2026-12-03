import logging

from flask import current_app, url_for
from flask_mail import Message

from .extensions import mail

log = logging.getLogger(__name__)


def _send(subject, recipients, body, link=None):
    if not current_app.config.get("MAIL_SERVER"):
        if link:
            log.warning("MAIL_SERVER not configured; email not sent: %s (link: %s)", subject, link)
        else:
            log.warning("MAIL_SERVER not configured; email not sent: %s", subject)
        return False
    msg = Message(subject=subject, recipients=recipients, body=body)
    mail.send(msg)
    return True


def send_verification(user, token):
    link = url_for("auth.verify", token=token, _external=True)
    body = (
        f"Hi {user.username},\n\n"
        f"Confirm your PLAYZONE email address:\n{link}\n\n"
        "The link expires in 24 hours. If you did not register, ignore this message."
    )
    sent = _send("Confirm your PLAYZONE account", [user.email], body, link=link)
    current_app.extensions.setdefault("outbox", []).append({"to": user.email, "link": link})
    return sent, link


def send_reset(user, token):
    link = url_for("auth.reset", token=token, _external=True)
    body = (
        f"Hi {user.username},\n\n"
        f"Reset your PLAYZONE password:\n{link}\n\n"
        "The link expires in 1 hour and can be used once. If you did not request it, ignore this message."
    )
    sent = _send("Reset your PLAYZONE password", [user.email], body, link=link)
    current_app.extensions.setdefault("outbox", []).append({"to": user.email, "link": link})
    return sent, link


def send_contact(name, email, body):
    target = current_app.config.get("CONTACT_EMAIL")
    return _send(f"PLAYZONE contact form: {name}", [target], f"From: {name} <{email}>\n\n{body}")
