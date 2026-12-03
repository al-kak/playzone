import os

from playzone import create_app
from playzone.extensions import socketio

app = create_app()

if __name__ == "__main__":
    debug = (
        os.environ.get("FLASK_ENV", "development") != "production"
        and os.environ.get("DEBUG", "1") not in ("0", "false", "no")
    )
    socketio.run(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=debug,
        allow_unsafe_werkzeug=True,
    )
