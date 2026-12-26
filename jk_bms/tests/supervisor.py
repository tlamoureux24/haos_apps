"""Answers like the Supervisor to the only question the app asks it. For the tests."""

import http.server
import json

BROKER = {"host": "core-mosquitto", "port": 1883, "ssl": False, "protocol": "3.1.1", "username": "addons",
          "password": "test-only"}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        good = self.path == "/services/mqtt" and self.headers.get("Authorization") == "Bearer test-token"
        self.send_response(200 if good else 403)
        self.end_headers()
        self.wfile.write(json.dumps({"result": "ok", "data": BROKER} if good else {}).encode())


http.server.HTTPServer(("0.0.0.0", 80), Handler).serve_forever()
