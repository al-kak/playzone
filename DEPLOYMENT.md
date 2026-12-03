# Deploying PLAYZONE

**Current production deployment:** https://playzone-o38e.onrender.com
(Render web service `playzone` + Render PostgreSQL `playzone-db`, Frankfurt.)

This project is deployment-ready for **Render** (web service) with
**PostgreSQL**. It also works on Railway, Fly.io, Koyeb or any host that runs
`gunicorn`.

```
Browser ──HTTPS──► Render (gunicorn + gevent, 1 worker)
                        │
                        ├── PostgreSQL (DATABASE_URL)
                        └── Socket.IO (same process, WebSocket)
```

The whole app is one process: Flask serves the SPA, the REST API and the
Socket.IO endpoint. State that must survive restarts lives in PostgreSQL; only
transient matchmaking queues live in memory.

---

## 1. What is already configured

| File | Purpose |
| --- | --- |
| `render.yaml` | Render Blueprint: web service + Postgres + env vars |
| `Procfile` | `web:` command for Heroku-style hosts |
| `.python-version` | Python 3.12.8 |
| `requirements.txt` | Runtime deps incl. gunicorn, gevent, psycopg 3 |
| `migrations/` | Alembic schema (initial revision committed) |
| `scripts/prod_smoke.py` | End-to-end check against a live URL |
| `/healthz` | Health probe (DB connectivity + build hash) |

Production behaviour is automatic when `FLASK_ENV=production`:

- debugger and reloader off;
- `SESSION_COOKIE_SECURE` / `REMEMBER_COOKIE_SECURE` on;
- `ProxyFix` trusts one hop of `X-Forwarded-Proto/Host/For` (correct HTTPS
  redirects and reset links);
- HSTS, CSP, `nosniff`, `X-Frame-Options`, `Permissions-Policy`;
- static assets cached for a year and busted by `?v=<build-hash>`;
- weak `SECRET_KEY` values are refused at startup;
- `DATABASE_URL` accepts `postgres://`, `postgresql://` and
  `postgresql+psycopg://` and normalises to the psycopg 3 driver.

---

## 2. Push the code to GitHub

```bash
cd playzone
git init
git add .
git commit -m "PLAYZONE production deployment"
git branch -M main
git remote add origin https://github.com/<you>/playzone.git
git push -u origin main
```

`.env`, `instance/`, `*.db`, `.venv/` and caches are git-ignored. Verify with:

```bash
git status --ignored
```

---

## 3. Deploy on Render

### Option A — Blueprint (recommended, creates DB automatically)

1. Sign in at <https://dashboard.render.com>.
2. **New → Blueprint**.
3. Connect the `playzone` repository.
4. Render reads `render.yaml`, creates:
   - `playzone` web service (Python, free plan, Frankfurt);
   - `playzone-db` PostgreSQL (free plan);
   - `DATABASE_URL`, `SECRET_KEY` (generated), `FLASK_ENV=production`, etc.
5. When prompted for the `sync: false` secrets, set:
   - `ADMIN_PASSWORD` — a strong password for `admin@playzone.local`
     (leave empty to skip admin creation, then use `flask create-admin`).
   - `MAIL_*` — leave empty to disable email (see limitations).
   - `CONTACT_EMAIL`, `JURISDICTION` — your real details.
6. **Apply**. First build takes ~3–5 minutes.

### Option B — Manual web service

1. **New → PostgreSQL** (free) → copy the **Internal Database URL**.
2. **New → Web Service** → connect the repo.
3. Settings:
   - Runtime: **Python 3**
   - Build: `pip install --upgrade pip && pip install -r requirements.txt`
   - Start: `flask --app app init-db && gunicorn -k gevent -w 1 --timeout 120 --graceful-timeout 30 --bind 0.0.0.0:$PORT app:app`
   - Health check: `/healthz`
4. Environment:
   ```
   FLASK_ENV=production
   SECRET_KEY=<64+ random chars>
   DATABASE_URL=<internal Postgres URL>
   SOCKETIO_ASYNC_MODE=gevent
   SESSION_COOKIE_SECURE=1
   BEHIND_PROXY=1
   ADMIN_EMAIL=admin@playzone.local
   ADMIN_PASSWORD=<strong password>
   ```

`SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

> Never commit `.env` or paste secrets into the repository. Render stores them
> encrypted and injects them at runtime.

---

## 4. Database lifecycle

`init-db` runs on every boot, before gunicorn:

1. `flask db upgrade` — applies Alembic migrations (creates the schema on a
   fresh database, stamps `alembic_version`);
2. seeds games, achievements, challenges and the quiz bank (idempotent);
3. creates the admin **only if** `ADMIN_PASSWORD` is set and the account is
   missing.

Schema changes later:

```bash
flask db migrate -m "describe change"
flask db upgrade
git add migrations/ && git commit -m "migration: describe change"
```

The next deploy applies it automatically.

Backups (from any machine with `psql`):

```bash
pg_dump "$DATABASE_URL" --no-owner --format=custom -f playzone-$(date +%F).dump
pg_restore --clean --no-owner -d "$DATABASE_URL" playzone-$(date +%F).dump
```

---

## 5. Free-tier limits you must know

| Limit | Impact | Mitigation |
| --- | --- | --- |
| Web service spins down after 15 min idle | First request takes ~1 min | Paid instance, or an uptime pinger |
| **Free Postgres expires after 30 days** | Data deleted after a 14-day grace period | Upgrade the DB, or point `DATABASE_URL` at Neon/Supabase (free, persistent) |
| Outbound SMTP (25/465/587) blocked | Verification/reset emails cannot be sent | Use an HTTP email API, or leave email disabled (reset links go to logs) |
| 512 MB RAM / 0.1 CPU | Fine for this app; heavy concurrency is slow | Paid instance |
| One instance | In-memory matchmaking queue resets on restart | Rooms/moves are in Postgres and survive |

Switching to Neon (persistent free Postgres):

1. Create a project at <https://neon.tech>, copy the connection string.
2. Render → `playzone` → Environment → edit `DATABASE_URL` to
   `postgresql://user:pass@ep-xxx.neon.tech/playzone?sslmode=require`.
3. Save; Render redeploys and `init-db` creates the schema.

---

## 6. Verify the deployment

```bash
python scripts/prod_smoke.py https://<your-service>.onrender.com
```

It checks (against the real network, not a test client):

- HTTPS, HSTS, CSP, secure/HttpOnly/SameSite cookies;
- home page, 17 pages, all static assets, EN/FR/AR dictionaries;
- registration, login, logout, session invalidation;
- quiz scoring, chess move + AI reply, 2048/memory/word session start;
- database persistence (games counted, profile), global and weekly leaderboards;
- Socket.IO: room creation, join, two moves, resign, no server errors;
- `/healthz` database connectivity.

Run it after every deploy. It creates throwaway accounts
(`prodcheck-*@example.com`) — delete them from the admin panel if you wish.

---

## 7. Operations

- **Logs**: Render → service → Logs. Password-reset links are logged here when
  SMTP is not configured.
- **Restart / redeploy**: Render → Manual Deploy → Deploy latest commit.
- **Rollback**: Render keeps the two previous deploys on free plans.
- **Admin**: `https://<host>/admin` (role-protected server-side).
- **Health**: `https://<host>/healthz` returns
  `{"status":"ok","database":true,"version":"<build>"}`.

---

## 8. Scaling beyond one instance

Socket.IO state (matchmaking queue, sid map) is per process, and Flask-Limiter
defaults to in-memory storage. To run multiple instances:

1. Add Redis (Render Key Value) and set
   `RATE_LIMIT_STORAGE=redis://…` and
   `SOCKETIO_MESSAGE_QUEUE=redis://…` (wire it in `socketio.init_app`).
2. Enable sticky sessions on the load balancer.
3. Keep the same `SECRET_KEY` across instances (sessions are signed cookies).

For the current scope, **one gevent worker** is the correct, tested setup.

---

## 9. Security checklist before going public

- [ ] `SECRET_KEY` is random and at least 32 bytes.
- [ ] `FLASK_ENV=production` (debugger off).
- [ ] `SESSION_COOKIE_SECURE=1` and HTTPS enabled.
- [ ] `DATABASE_URL` uses a dedicated DB user with a strong password.
- [ ] `ADMIN_PASSWORD` is strong and unique; change it after first login.
- [ ] Legal pages updated (`COMPANY_NAME`, `CONTACT_EMAIL`, `JURISDICTION`,
      `LEGAL_UPDATED`) and reviewed.
- [ ] No `.env`, dump or credential committed (`git status --ignored`).
- [ ] `scripts/prod_smoke.py` passes against the public URL.
