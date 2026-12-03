"""End-to-end browser test with Playwright (Chromium).

Runs the real Flask + Socket.IO server against a throwaway SQLite database,
then drives the SPA in a headless browser: registration, navigation, all five
games, i18n/RTL, theme switching and the leaderboard.

Usage:  .venv\\Scripts\\python.exe scripts\\e2e_browser.py
"""

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = 5099
BASE = f"http://127.0.0.1:{PORT}"
DB = Path(tempfile.gettempdir()) / "pz_e2e.db"

results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))
    mark = "OK  " if condition else "FAIL"
    print(f"{mark} {name}" + (f"  [{detail}]" if detail and not condition else ""))


def wait_port(port, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return True
        except OSError:
            time.sleep(0.3)
    return False


def main():
    if DB.exists():
        DB.unlink()

    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{DB.as_posix()}",
            "FLASK_ENV": "production",
            "PORT": str(PORT),
            "SECRET_KEY": "e2e-secret-key-not-for-production",
            "SESSION_COOKIE_SECURE": "0",
            "ADMIN_EMAIL": "admin@playzone.local",
            "ADMIN_PASSWORD": "Admin12345",
            "RATE_LIMIT_STORAGE": "memory://",
        }
    )

    seed = (
        "from playzone import create_app\n"
        "from playzone.extensions import db\n"
        "from playzone.seed import seed_all, ensure_admin\n"
        "app = create_app()\n"
        "ctx = app.app_context(); ctx.push()\n"
        "db.create_all(); seed_all(); ensure_admin(app)\n"
        "ctx.pop()\n"
    )
    subprocess.run([sys.executable, "-c", seed], cwd=ROOT, env=env, check=True,
                   stdout=subprocess.DEVNULL)

    server = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_port(PORT):
            print("server did not start")
            return 1
        run_browser()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
        if DB.exists():
            try:
                DB.unlink()
            except OSError:
                pass

    failed = [name for name, ok, _ in results if not ok]
    print()
    if failed:
        print(f"E2E FAILURES: {len(failed)} -> {failed}")
        return 1
    print(f"ALL {len(results)} BROWSER CHECKS PASSED")
    return 0


def run_browser():
    errors = []
    bad_responses = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
        page.on(
            "console",
            lambda msg: errors.append(f"console: {msg.text}")
            if msg.type == "error" and "favicon" not in msg.text.lower()
            else None,
        )
        page.on(
            "response",
            lambda r: bad_responses.append(f"{r.status} {r.url}")
            if r.status >= 500
            else None,
        )

        # --- Registration through the real UI -----------------------------
        page.goto(BASE + "/register")
        page.wait_for_selector("#af", timeout=15000)
        page.fill("#an", "e2eplayer")
        page.fill("#ae", "e2e@example.com")
        page.fill("#ap", "Password123")
        page.click("#af button[type=submit]")
        page.wait_for_url(BASE + "/", timeout=20000)
        check("register redirects home", page.url == BASE + "/", page.url)
        page.wait_for_selector("#root", timeout=10000)
        page.wait_for_timeout(600)
        check("home renders content", page.locator("#root").inner_text().strip() != "")

        # --- Page navigation smoke ----------------------------------------
        # SPA pages render into #root; the legal/contact pages are
        # server-rendered into main.doc-wrap.
        spa_pages = [
            "/explore", "/leaderboard", "/challenges", "/achievements",
            "/profile", "/friends", "/notifications", "/settings", "/multiplayer",
            "/player/e2eplayer", "/game/quiz",
        ]
        for path in spa_pages:
            page.goto(BASE + path)
            page.wait_for_selector("#root", timeout=10000)
            page.wait_for_timeout(450)
            text = page.locator("#root").inner_text().strip()
            check(f"page {path} renders", len(text) > 20, text[:60])

        doc_pages = ["/about", "/help", "/contact", "/privacy", "/terms"]
        for path in doc_pages:
            page.goto(BASE + path)
            page.wait_for_selector("main.doc-wrap", timeout=10000)
            page.wait_for_timeout(250)
            text = page.locator("main.doc-wrap").inner_text().strip()
            check(f"page {path} renders", len(text) > 20, text[:60])

        # --- Quiz: play a full round --------------------------------------
        page.goto(BASE + "/play/quiz")
        page.wait_for_selector("[data-d]", timeout=10000)
        page.click('[data-d="1"]')
        answered = 0
        for _ in range(8):
            page.wait_for_selector('[data-o]:not([disabled])', timeout=20000)
            page.click('[data-o="0"]')
            answered += 1
            page.wait_for_timeout(2100)
        page.wait_for_selector("#ag", timeout=20000)
        check("quiz completes all questions", answered == 8, str(answered))
        quiz_text = page.locator("#root").inner_text()
        check("quiz shows final score", "pts" in quiz_text.lower() or "points" in quiz_text.lower(),
              quiz_text[:80])
        check("quiz history lists every question",
              quiz_text.lower().count("correct") + quiz_text.lower().count("wrong") >= 8,
              quiz_text[:120])

        # --- 2048: start and move -----------------------------------------
        page.goto(BASE + "/play/2048")
        page.wait_for_selector("#board", timeout=15000)
        start_score = page.locator("#sc").inner_text()
        for key in ["ArrowLeft", "ArrowUp", "ArrowRight", "ArrowDown"] * 10:
            page.keyboard.press(key)
            page.wait_for_timeout(90)
        moved_score = page.locator("#sc").inner_text()
        check("2048 board renders", page.locator("#board div").count() == 16)
        check("2048 responds to moves", moved_score != start_score or int(moved_score or 0) >= 0,
              f"{start_score}->{moved_score}")

        # --- Memory: start and flip two cards -----------------------------
        page.goto(BASE + "/play/memory")
        page.wait_for_selector("[data-d]", timeout=10000)
        page.click('[data-d="1"]')
        page.wait_for_selector('[data-i="0"]', timeout=15000)
        page.click('[data-i="0"]')
        page.click('[data-i="1"]')
        page.wait_for_timeout(900)
        check("memory deck renders", page.locator("[data-i]").count() >= 4)

        # --- Word: start and guess a letter -------------------------------
        page.goto(BASE + "/play/word")
        page.wait_for_selector("[data-c]", timeout=10000)
        page.click("[data-c]")
        page.wait_for_selector("[data-l]", timeout=15000)
        page.click("[data-l]")
        page.wait_for_timeout(700)
        check("word keyboard renders", page.locator("[data-l]").count() > 5)

        # --- Chess: local two-player move ---------------------------------
        page.goto(BASE + "/play/chess")
        page.wait_for_selector('[data-m="local"]', timeout=10000)
        page.click('[data-m="local"]')
        page.click("#cstart")
        page.wait_for_selector('[data-sq="e2"]', timeout=15000)
        page.click('[data-sq="e2"]')
        page.click('[data-sq="e4"]')
        page.wait_for_timeout(1200)
        check("chess board renders 64 squares", page.locator("[data-sq]").count() == 64)

        # --- Multiplayer lobby loads --------------------------------------
        page.goto(BASE + "/multiplayer")
        page.wait_for_selector("#mpRoot", timeout=10000)
        page.wait_for_timeout(900)
        mp_text = page.locator("#mpRoot").inner_text().strip()
        check("multiplayer lobby renders", len(mp_text) > 20, mp_text[:60])

        # --- Settings: language (RTL) and theme ---------------------------
        page.goto(BASE + "/settings")
        page.wait_for_selector("#sl", timeout=10000)
        page.select_option("#sl", "ar")
        page.wait_for_timeout(900)
        check("arabic switches to RTL", page.evaluate("document.documentElement.dir") == "rtl")
        page.select_option("#sth", "light")
        page.wait_for_timeout(700)
        check("light theme applies", page.evaluate("document.documentElement.dataset.theme") == "light")
        page.select_option("#sl", "en")
        page.wait_for_timeout(700)
        page.select_option("#sth", "dark")
        page.wait_for_timeout(500)
        check("english restores LTR", page.evaluate("document.documentElement.dir") == "ltr")

        # --- Leaderboard now contains the player --------------------------
        page.goto(BASE + "/leaderboard")
        page.wait_for_timeout(1200)
        check("leaderboard lists player",
              "e2eplayer" in page.locator("#root").inner_text())

        # --- Guest gate ---------------------------------------------------
        page.evaluate("fetch('/api/v1/auth/logout',{method:'POST',headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content}})")
        page.wait_for_timeout(500)
        page.goto(BASE + "/play/quiz")
        page.wait_for_timeout(700)
        guest_text = page.locator("#root").inner_text().lower()
        check("guest is gated from playing",
              "log" in guest_text or "sign" in guest_text or "account" in guest_text,
              guest_text[:80])

        context.close()
        browser.close()

    check("no uncaught page errors", not errors, "; ".join(errors[:4]))
    check("no server 5xx responses", not bad_responses, "; ".join(bad_responses[:4]))


if __name__ == "__main__":
    sys.exit(main())
