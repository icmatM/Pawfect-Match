"""Local classroom HTTP server. Run with python server.py --open."""
import argparse
import json
import mimetypes
import os
import sqlite3
import threading
import webbrowser
from contextlib import closing
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import shelter

PUBLIC = Path(__file__).resolve().parent / "public"
DATABASE = Path(os.getenv("PAW_DB", str(Path.home() / ".pawfect-match" / "shelter.sqlite3")))


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, body, kind="application/json; charset=utf-8", cookie=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store" if kind.startswith("application/json") else "no-cache")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if cookie is not None:
            self.send_header("Set-Cookie", f"paw={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age={28800 if cookie else 0}")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/state":
            return self.api("state")
        target = (PUBLIC / (path.lstrip("/") or "index.html")).resolve()
        if PUBLIC not in target.parents or not target.is_file():
            return self.respond(404, {"error": "File not found."})
        # Windows may map .js to text/plain through local file associations.
        types = {".js":"text/javascript", ".css":"text/css", ".webp":"image/webp",
                 ".svg":"image/svg+xml", ".ttf":"font/ttf", ".html":"text/html; charset=utf-8"}
        kind = types.get(target.suffix) or mimetypes.guess_type(target.name)[0]
        self.respond(200, target.read_bytes(), kind or "application/octet-stream")

    def do_POST(self):
        if not self.path.startswith("/api/") or self.path == "/api/state":
            return self.respond(404, {"error": "Unknown operation."})
        if self.headers.get_content_type() != "application/json" or self.headers.get("X-Pawfect") != "1":
            return self.respond(403, {"error": "Expected a request from the app."})
        self.api(self.path[5:])

    def api(self, action):
        try:
            data = {}
            if self.command == "POST":
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 16384:
                    raise shelter.Problem("Invalid request size.", 413)
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("paw")
            token = cookie.value if cookie else ""
            new_cookie = None
            with closing(shelter.connect(self.server.database)) as db, db:
                # One transaction covers validation, status changes and the returned view.
                db.execute("BEGIN" if action == "state" else "BEGIN IMMEDIATE")
                if action in ("register", "login", "logout", "demo"):
                    if action == "demo":
                        new_cookie = shelter.demo_session(db, data)
                    elif action == "logout":
                        new_cookie = ""
                    else:
                        new_cookie = shelter.authenticate(db, data, action == "register")
                    db.execute("DELETE FROM sessions WHERE token_hash=?", (shelter.token_hash(token),))
                    token = new_cookie
                user = shelter.current_user(db, token)
                if action not in ("register", "login", "logout", "demo", "state"):
                    shelter.change(db, user, action, data)
                result = shelter.state(db, user)
            self.respond(200, result, cookie=new_cookie)
        except shelter.Problem as error:
            self.respond(error.status, {"error": str(error)})
        except (ValueError, CookieError, RecursionError):
            self.respond(400, {"error": "Invalid request."})
        except sqlite3.Error as error:
            self.log_error("Database error: %s", error)
            self.respond(503, {"error": "Database unavailable. Please try again."})


def make_server(database, port=8000, host="127.0.0.1"):
    database.parent.mkdir(exist_ok=True, parents=True)
    with closing(shelter.connect(database)) as db:
        shelter.initialize(db)
    server = ThreadingHTTPServer((host, port), Handler)
    server.database = database
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with make_server(DATABASE, args.port) as app:
        url = f"http://127.0.0.1:{app.server_port}/"
        print(f"Pawfect Match is running at {url}\nKeep this window open. Press Ctrl+C to stop.")
        if args.open:
            threading.Timer(0.4, webbrowser.open, args=(url,)).start()
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            pass
