"""Regenerate the shareable PLAYZONE link files with this PC's current LAN IP.

Usage:
    python scripts/make_link.py [output_dir]

Writes PLAYZONE.html (works on any device) and PLAYZONE.url (Windows shortcut).
The default output directory is the project root.
"""

import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else ROOT
PORT = 5000

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PLAYZONE - Open the site</title>
<meta http-equiv="refresh" content="1;url={url}">
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; min-height: 100vh; display: grid; place-items: center;
    background: radial-gradient(circle at 50% 0%, #241b45 0%, #0b0b14 55%, #06060b 100%);
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    color: #e9e9f2; padding: 24px; text-align: center;
  }}
  .card {{
    max-width: 520px; width: 100%; padding: 36px 28px 30px;
    background: rgba(20, 18, 34, .82); border: 1px solid rgba(140, 120, 255, .28);
    border-radius: 18px; box-shadow: 0 24px 60px rgba(0, 0, 0, .55);
    backdrop-filter: blur(8px);
  }}
  .logo {{
    font-size: 34px; font-weight: 800; letter-spacing: 3px; margin: 0 0 6px;
    background: linear-gradient(90deg, #a78bfa, #22d3ee);
    -webkit-background-clip: text; background-clip: text; color: transparent;
  }}
  .tag {{ color: #9a97b5; font-size: 13px; letter-spacing: 1.4px; text-transform: uppercase; margin: 0 0 26px; }}
  .btn {{
    display: inline-block; margin: 4px 0 18px; padding: 14px 30px;
    border-radius: 12px; font-weight: 700; font-size: 16px; text-decoration: none;
    color: #0b0b14; background: linear-gradient(90deg, #a78bfa, #22d3ee);
    box-shadow: 0 10px 26px rgba(120, 110, 255, .35);
  }}
  .btn:hover {{ filter: brightness(1.08); }}
  .url {{
    display: block; margin: 0 auto 20px; padding: 10px 12px; max-width: 100%;
    font-family: ui-monospace, Consolas, monospace; font-size: 14px;
    color: #22d3ee; background: rgba(34, 211, 238, .08);
    border: 1px dashed rgba(34, 211, 238, .35); border-radius: 10px;
    word-break: break-all; user-select: all;
  }}
  .note {{
    text-align: left; font-size: 13px; line-height: 1.65; color: #a8a5c0;
    border-top: 1px solid rgba(255, 255, 255, .08); padding-top: 16px; margin-top: 6px;
  }}
  .note b {{ color: #e9e9f2; }}
  .note ul {{ margin: 8px 0 0; padding-left: 18px; }}
  .note li {{ margin: 4px 0; }}
</style>
</head>
<body>
  <main class="card">
    <h1 class="logo">PLAYZONE</h1>
    <p class="tag">Real games &middot; Real scores</p>

    <a class="btn" href="{url}">Open PLAYZONE &rarr;</a>
    <span class="url">{url}</span>

    <div class="note">
      <b>Redirecting automatically&hellip;</b> If nothing happens, click the button above.
      <ul>
        <li>Your device must be on the <b>same Wi-Fi / network</b> as the host PC.</li>
        <li>The host PC must be <b>running the server</b> (the PowerShell window stays open).</li>
        <li>If it doesn't load, Windows Firewall may be blocking port {port} on the host PC.</li>
      </ul>
    </div>
  </main>
  <script>setTimeout(function () {{ location.replace("{url}"); }}, 900);</script>
</body>
</html>
"""

SHORTCUT = """[InternetShortcut]
URL={url}
IconFile=%SystemRoot%\\system32\\SHELL32.dll
IconIndex=13
"""


def lan_ip():
    """Best-effort LAN address (no traffic is actually sent)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def main():
    ip = lan_ip()
    url = f"http://{ip}:{PORT}"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    html_path = OUT_DIR / "PLAYZONE.html"
    url_path = OUT_DIR / "PLAYZONE.url"
    html_path.write_text(HTML.format(url=url, port=PORT), encoding="utf-8")
    url_path.write_text(SHORTCUT.format(url=url + "/"), encoding="utf-8")

    print(f"Link target : {url}")
    print(f"Written     : {html_path}")
    print(f"Written     : {url_path}")
    print("Share PLAYZONE.html (any device) or PLAYZONE.url (Windows).")


if __name__ == "__main__":
    main()
