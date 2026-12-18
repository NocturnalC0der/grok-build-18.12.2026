"""Tiny local stand-in for the toolbox, to test the Chrome extension.

Run:   python extension\\test_toolbox.py
Then:  in the extension popup set URL = http://localhost:8765 and token = test, Save.
       Keep a shop.oebbtickets.at tab open. Within a few seconds the trains print here.
Uses only the Python standard library.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

JOBS = [{
    "id": "1",
    "tool": "search_connections",
    "args": {"from": "Wien Hbf", "to": "Salzburg Hbf", "datetime": "2026-12-19T09:00"},
}]


class Handler(BaseHTTPRequestHandler):
    def _ok_token(self):
        return self.headers.get("Authorization") == "Bearer test"

    def do_GET(self):
        if self.path != "/tab/next" or not self._ok_token():
            self.send_response(404); self.end_headers(); return
        if not JOBS:
            self.send_response(204); self.end_headers(); return
        body = json.dumps(JOBS.pop(0)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)
        print(">> sent job to the ÖBB tab, waiting for the answer...")

    def do_POST(self):
        if self.path != "/tab/result" or not self._ok_token():
            self.send_response(404); self.end_headers(); return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(204); self.end_headers()
        if not data.get("ok"):
            print("FAILED:", data.get("error"))
            return
        print("SUCCESS: real ÖBB trains from your tab:")
        for t in data["result"][:5]:
            print(f'  {t["departure"][11:16]} -> {t["arrival"][11:16]}  {t["trains"]}  €{t["price_eur"]}')

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Test toolbox on http://localhost:8765 (Ctrl+C to stop)")
    HTTPServer(("localhost", 8765), Handler).serve_forever()
