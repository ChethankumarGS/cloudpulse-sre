"""Tiny service used to exercise the stack: /health returns 200, logs JSON lines."""
import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        t0 = time.perf_counter()
        code = 200 if self.path == "/health" else 404
        self.send_response(code)
        self.end_headers()
        self.wfile.write(b"ok" if code == 200 else b"not found")
        print(json.dumps({"level": "info" if code == 200 else "error", "msg": f"GET {self.path}",
                          "status": code, "duration_ms": round((time.perf_counter() - t0) * 1000, 3)}), flush=True)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), H).serve_forever()
