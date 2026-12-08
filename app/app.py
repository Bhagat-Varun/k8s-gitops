#!/usr/bin/env python3
"""Tiny HTTP demo app for a local GitOps lab.

Only the Python standard library is used, so the image stays small
and the build is fast and reproducible.
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "v1"
PORT = 8000


class DemoHandler(BaseHTTPRequestHandler):
    server_version = "demo-app/" + VERSION

    def _send_json(self, status, payload):
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._send_json(200, {"status": "ok", "version": VERSION})
        elif path == "/":
            self._send_json(
                200,
                {
                    "message": "Hello from demo-app",
                    "version": VERSION,
                    "hostname": os.environ.get("HOSTNAME", "unknown"),
                },
            )
        else:
            self._send_json(404, {"error": "not found", "path": path})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), DemoHandler)
    print("demo-app " + VERSION + " listening on 0.0.0.0:" + str(PORT), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
