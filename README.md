# PLAYZONE

A complete, server-authoritative browser gaming platform built with Flask and
vanilla JavaScript. The original PLAYZONE look and feel (dark HUD, purple/cyan
accent, animated covers, single-page navigation) is preserved, but the demo
backend has been replaced with real accounts, a database, validated scoring,
leaderboards, social features and realtime multiplayer chess.

> **No mock data.** Every score, rank, friend request, notification and chess
> move is stored in the database and validated on the server.

**Live site:** https://playzone-o38e.onrender.com

---

## Highlights

- **Real authentication** — Argon2id password hashing, signed sessions,
  optional email verification, password recovery, "log out everywhere" via a
  session version counter, account deletion.
- **Server-authoritative games** — the browser never sends points. Quiz and
  word rounds are graded on the server, 2048 moves are replayed from the seed,
  memory flips are validated, and chess is owned by `python-chess`.
- **Real leaderboards** — global, weekly and monthly, optionally filtered by
  game, computed from finished and validated sessions.
- **Five polished games** — Quiz, Memory, 2048, Chess (full rules + AI) and
  Word Puzzle, each with difficulty, history/bests and animations.
- **Realtime multiplayer chess** — Socket.IO rooms, public lobby, join by code,
  matchmaking, chat, invites, resign/draw, reconnect.
- **Social layer** — friends, presence, invites, blocking, reporting, chat.
- **Progression** — XP, levels, achievements, daily/weekly challenges and
  notifications.
- **Full i18n** — English, French and Arabic with RTL support (540 keys each,
  parity enforced by tests).
- **Admin dashboard** — server-rendered, role-protected moderation, quiz bank
  management, reports and leaderboard tools.
- **Security** — CSRF, rate limiting, CSP and security headers, parameterized
  ORM queries, escaped output, safe error pages, secure cookie options.
- **Legal/platform pages** — About, Help/FAQ, Contact, Privacy, Terms.
- **Tests** — 19 pytest tests, a full API smoke script and a 34-check headless
  browser end-to-end suite.

---

## Tech stack

| Layer | Choice |
| --- | --- |
| Web | Flask 3, Jinja2 |
| Data | SQLAlchemy / Flask-SQLAlchemy (SQLite by default, PostgreSQL-ready) |
| Auth | Flask-Login, Flask-WTF CSRF, Argon2id |
| Realtime | Flask-SocketIO (Socket.IO client served locally) |
| Games | `python-chess`, deterministic server-side RNG |
| Mail | Flask-Mail (optional; disabled when `MAIL_SERVER` is empty) |
| Tests | pytest, Playwright (Chromium) |
| Frontend | Vanilla JS SPA (`window.PZ`), no build step |

---

## Project layout

```
playzone/
├─ app.py                     # entry point: create_app() + socketio.run()
├─ render.yaml                # Render Blueprint (web service + Postgres)
├─ Procfile                   # gunicorn start command for other hosts
├─ DEPLOYMENT.md              # production deployment guide
├─ requirements.txt
├─ requirements-dev.txt
├─ .env.example
├─ .python-version
├─ playzone/                  # application package
│  ├─ __init__.py             # app factory, proxy, health, CSP, error handlers, CLI
│  ├─ config.py               # dev/production config, Postgres URL normalisation
│  ├─ extensions.py           # db / login / csrf / limiter / mail / socketio
│  ├─ models.py               # 19 tables (users, sessions, social, rooms, …)
│  ├─ security.py             # Argon2, token hashing, validation helpers
│  ├─ services.py             # scoring, achievements, challenges, leaderboard
│  ├─ auth.py                 # register/login/verify/reset/delete
│  ├─ api.py                  # REST API (/api/v1/…)
│  ├─ views.py                # pages, legal pages, admin, i18n route
│  ├─ realtime.py             # Socket.IO chess rooms, matchmaking, chat
│  ├─ mailer.py               # verification / reset email
│  ├─ seed.py                 # games, achievements, challenges, quiz bank
│  ├─ i18n.py                 # translation loader + t()
│  └─ games/                  # server-side game engines + RNG
├─ migrations/                # Alembic revisions (initial schema committed)
├─ templates/                 # Jinja: SPA shell, legal, auth, admin
├─ static/
│  ├─ css/                    # main.css, pages.css
│  └─ js/                     # app.js, api.js, multiplayer.js, rng.js, games/
├─ translations/              # en.json, fr.json, ar.json
├─ tests/                     # pytest suite
└─ scripts/                   # smoke.py, e2e_browser.py, prod_smoke.py, package.py
```

---

## Quick start (Windows PowerShell)

```powershell
cd C:\Users\DELL\playzone
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
# Edit .env: set a long random SECRET_KEY and an ADMIN_PASSWORD

$env:FLASK_APP = "app"
flask seed          # creates tables + games/achievements/quiz + admin
python app.py       # http://127.0.0.1:5000
```

On macOS/Linux:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then edit it
export FLASK_APP=app
flask seed
python app.py
```

`flask seed` is idempotent: it creates missing tables and upserts games,
achievements, challenges and quiz questions. It also creates the first admin
**only if** `ADMIN_PASSWORD` is set. Without it the app still runs; you can add
an admin later with `flask create-admin`.

---

## Environment variables

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | insecure dev value | **Required in production.** Session/CSRF signing. |
| `FLASK_ENV` | `development` | Set to `production` to enforce a real `SECRET_KEY`. |
| `DATABASE_URL` | `sqlite:///playzone.db` | Any SQLAlchemy URL, e.g. PostgreSQL. |
| `SESSION_COOKIE_SECURE` | `0` | Set to `1` when served over HTTPS. |
| `MAIL_SERVER` | empty | SMTP host. Empty = email disabled. |
| `MAIL_PORT` | `587` | SMTP port. |
| `MAIL_USE_TLS` | `1` | STARTTLS. |
| `MAIL_USERNAME` / `MAIL_PASSWORD` | empty | SMTP credentials. |
| `MAIL_DEFAULT_SENDER` | `no-reply@playzone.local` | From address. |
| `ADMIN_EMAIL` | `admin@playzone.local` | Email created by `flask seed`. |
| `ADMIN_PASSWORD` | empty | Password for the seeded admin. |
| `SOCKETIO_ASYNC_MODE` | `threading` | Use `gevent` in production. |
| `RATE_LIMIT_STORAGE` | `memory://` | Use Redis in production. |
| `COMPANY_NAME` | `PLAYZONE` | Legal/contact pages. |
| `CONTACT_EMAIL` | `contact@playzone.local` | Contact page address. |
| `JURISDICTION` | `your country` | Legal pages. |
| `LEGAL_UPDATED` | `2026-01-01` | Legal "last updated" date. |

When `MAIL_SERVER` is empty, verification is disabled and password-reset links
are written to the server log instead of being emailed (never faked).

---

## Database

### SQLite (default, zero config)

The database lives at `instance/playzone.db`. `flask seed` calls
`db.create_all()`, so no separate migration step is needed for a fresh install.

### Migrations

Alembic is wired up and an initial revision is committed in `migrations/`.
`flask init-db` applies migrations, seeds content and creates the admin — it is
what production runs on every boot.

```bash
flask init-db                              # migrations + seed + admin
flask db migrate -m "describe change"      # after editing models.py
flask db upgrade                           # apply pending revisions
```

### PostgreSQL (production)

```bash
# .env or the host's environment
DATABASE_URL=postgresql://user:password@host:5432/playzone
flask init-db
```

`postgres://`, `postgresql://` and `postgresql+psycopg://` are all accepted and
normalised to the psycopg 3 driver. All queries use SQLAlchemy, so no code
changes are required. For production, also move rate-limit storage to Redis
(`RATE_LIMIT_STORAGE=redis://…`) when scaling beyond one worker.

### Reset

```bash
flask reset-db   # drops and recreates every table (asks for confirmation)
flask seed
```

---

## Administrators

```bash
flask create-admin you@example.com --username admin
```

The dashboard is at `/admin` and is protected by role checks on every route
(not just hidden in the UI): dashboard, users (suspend/activate/promote/demote),
quiz bank (per-locale add/delete), reports (resolve) and leaderboard tools.

---

## Running in production

The full, tested deployment guide is in **[DEPLOYMENT.md](DEPLOYMENT.md)**.
Short version:

```bash
# One process: Flask + API + Socket.IO, behind a TLS proxy
export FLASK_ENV=production
export SECRET_KEY=$(python -c "import secrets;print(secrets.token_hex(32))")
export DATABASE_URL=postgresql://user:pass@host:5432/playzone
export SOCKETIO_ASYNC_MODE=gevent
export SESSION_COOKIE_SECURE=1
export BEHIND_PROXY=1

flask --app app init-db
gunicorn -k gevent -w 1 --timeout 120 --bind 0.0.0.0:8000 app:app
```

`render.yaml` deploys exactly this to Render with a PostgreSQL database.
Production mode disables the debugger, enables secure cookies, trusts one
proxy hop for correct HTTPS URLs, sends HSTS, and refuses a weak `SECRET_KEY`.

For multiple workers, add Redis for rate limiting and the Socket.IO message
queue, and enable sticky sessions. The default single gevent worker is the
tested configuration.

Replace the legal placeholder values (`COMPANY_NAME`, `CONTACT_EMAIL`,
`JURISDICTION`, `LEGAL_UPDATED`) with real business details.

---

## Tests

```bash
# Backend: auth, games, scoring, social, admin, realtime, i18n parity
.\.venv\Scripts\python.exe -m pytest -q

# API smoke test against a fresh in-memory app (all pages + all games)
.\.venv\Scripts\python.exe scripts\smoke.py

# Headless browser end-to-end (registration, every page, every game,
# RTL, theme, leaderboard, guest gate) — needs Chromium once:
pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts\e2e_browser.py

# Production check against a live URL (HTTP + WebSocket + database)
.\.venv\Scripts\python.exe scripts\prod_smoke.py https://your-app.onrender.com
```

The browser suite drives the real Flask + Socket.IO server against a throwaway
SQLite database, so it does not touch your development data. `prod_smoke.py`
works against localhost or a public deployment and exercises the real network
stack: cookies, CSRF, static assets, all games, leaderboards, persistence and
multiplayer chess.

---

## Security model

- **Passwords** — Argon2id (`argon2-cffi`), rehashed on login when parameters
  change. Minimum length + letter/digit rules.
- **Sessions** — Flask-Login signed cookies, HttpOnly, SameSite=Lax, optional
  Secure. `session_version` invalidates every session on password change,
  suspension or "log out everywhere".
- **CSRF** — Flask-WTF on all state-changing requests; the SPA reads the token
  from a `<meta>` tag and sends `X-CSRFToken`.
- **Rate limiting** — Flask-Limiter on auth, games, social and room endpoints.
- **Authorization** — every admin route, room action and profile action checks
  ownership/role server-side.
- **Input/output** — parameterized SQLAlchemy queries, length/format validation,
  escaped output, JSON errors for API and safe HTML pages for browsers.
- **Headers/CSP** — `nosniff`, `DENY` framing, referrer policy, and a CSP that
  allows only same-origin scripts, local Socket.IO, and Google Fonts.
- **Secrets** — `.env`, `instance/`, databases and caches are git-ignored; no
  credentials are stored in the repository.

### Anti-cheat / scoring

| Game | Server rule |
| --- | --- |
| Quiz | Server picks questions, owns the timer, grades each answer, rejects double answers/timeouts. Score = `10 + seconds left` per correct answer. |
| Word | Server owns the word, validates letters, tracks wrong guesses. Score = `20 + 10 × (6 − wrong)`. |
| Memory | Server owns the deck and validates every flip; the deck is never sent to the client. Score = `max(10, (pairs×100 − moves×5) / 4)`. |
| 2048 | Server seeds a PRNG, replays the submitted move list and rejects no-op/illegal moves. Score = sum of merges. |
| Chess | `python-chess` validates moves, castling, en passant, promotion and checkmate; AI runs server-side. |
| Multiplayer | Moves are validated in the Socket.IO handler against the room's authoritative FEN. |

Clients may only send *inputs* (choices, letters, flips, moves) — never points.

---

## Internationalization

- `translations/en.json`, `fr.json`, `ar.json` — 540 keys each, identical key
  sets (checked by `test_i18n_route_and_parity`).
- Served at `/i18n/<locale>.json` (cached for one hour).
- Arabic switches the document to `dir="rtl"`; the layout uses logical CSS
  properties so navigation, cards and game boards mirror correctly.
- Guests pick a language via a `pz_lang` cookie; signed-in users store the
  locale on their account.
- Dark/light theme is also stored per user and applied before first paint.

---

## Games

- **Quiz** — categories, three difficulties, per-question timer, explanations,
  full answer history, server grading.
- **Memory** — three board sizes, animated flips, move/time/score tracking.
- **2048** — seeded deterministic board, sliding/merge animations, "continue
  after 2048", server replay validation.
- **Chess** — full legal-move chess vs. a server-side AI (three depths) or local
  two-player practice, promotion dialog, captured pieces, check/checkmate.
- **Word Puzzle** — categories, on-screen and physical keyboard, hints via
  remaining lives, reveal on finish.

---

## Known limitations

- Realtime multiplayer is designed for a single Socket.IO process by default.
  Scaling horizontally requires a message queue (e.g. Redis) and sticky
  sessions.
- SQLite is the default for local development; use PostgreSQL for production.
- Email delivery requires SMTP configuration. Without it, verification is
  disabled and reset links go to the server log.
- The chess AI is a bounded server-side search, not a full chess engine.
- Google Fonts are loaded from a CDN (allowed by the CSP); self-host them if you
  need a fully offline deployment.
- Legal pages ship with placeholder company/jurisdiction details and must be
  reviewed by a qualified professional before launch.

---

## License / contact

Add your license here. For product or legal questions, set `CONTACT_EMAIL` and
use the `/contact` page (messages are stored in the database and visible to
administrators).
