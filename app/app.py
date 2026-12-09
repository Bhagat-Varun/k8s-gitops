#!/usr/bin/env python3
"""Lively HTTP demo app for a local GitOps lab.

Serves an animated live status page on /, JSON stats on /stats, and
keeps /health as plain JSON for Kubernetes readiness/liveness probes.
"""

import json
import os
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "v3"
PORT = 8000
STARTED = time.monotonic()
REQUEST_COUNT = 0
LOCK = threading.Lock()


def count_request():
    global REQUEST_COUNT
    with LOCK:
        REQUEST_COUNT += 1
    return REQUEST_COUNT


def identity():
    return {
        "pod": os.environ.get("POD_NAME", "unknown"),
        "node": os.environ.get("NODE_NAME", "unknown"),
        "namespace": os.environ.get("POD_NAMESPACE", "default"),
        "pod_ip": os.environ.get("POD_IP", "unknown"),
    }


def stats():
    data = identity()
    data.update(
        {
            "version": VERSION,
            "uptime": int(time.monotonic() - STARTED),
            "requests": REQUEST_COUNT,
            "time": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
        }
    )
    return data


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>demo-app · Live GitOps Status</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    min-height: 100vh;
    padding: 32px 20px;
    font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
    color: #e8eefc;
    background: radial-gradient(circle at 15% 0%, #1b2a4a 0%, #0b1020 48%, #05070f 100%);
  }
  .wrap { max-width: 1000px; margin: 0 auto; }
  header { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; }
  h1 { font-size: clamp(26px, 5vw, 44px); margin: 0; letter-spacing: -0.03em; }
  .sub { color: #93a4c4; margin-top: 10px; font-size: 15px; }
  .pill {
    padding: 10px 18px; border-radius: 999px; font-weight: 800; letter-spacing: 0.04em;
    color: #06121f; background: linear-gradient(135deg, #22d3ee, #818cf8);
    box-shadow: 0 0 28px rgba(34, 211, 238, 0.45);
  }
  .live { display: inline-flex; align-items: center; gap: 9px; color: #4ade80; font-size: 15px; vertical-align: middle; }
  .dot { width: 11px; height: 11px; border-radius: 50%; background: #4ade80; animation: pulse 1.6s infinite; }
  @keyframes pulse { 70% { box-shadow: 0 0 0 14px rgba(74, 222, 128, 0); } 100% { box-shadow: 0 0 0 0 rgba(74, 222, 128, 0); } }
  .bar { height: 6px; border-radius: 999px; background: rgba(255, 255, 255, 0.09); overflow: hidden; margin: 26px 0 22px; }
  .bar > i {
    display: block; height: 100%; width: 40%;
    background: linear-gradient(90deg, #22d3ee, #a78bfa, #f472b6, #22d3ee);
    background-size: 200% 100%; animation: slide 3s linear infinite;
  }
  @keyframes slide { to { background-position: -200% 0; } }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 16px; }
  .card {
    background: rgba(255, 255, 255, 0.055); border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 18px; padding: 20px; backdrop-filter: blur(8px);
    box-shadow: 0 14px 34px rgba(0, 0, 0, 0.28); transition: transform 0.2s ease;
  }
  .card:hover { transform: translateY(-3px); }
  .label { font-size: 11px; text-transform: uppercase; letter-spacing: 0.14em; color: #8fa3c8; }
  .value { font-size: 21px; margin-top: 10px; font-variant-numeric: tabular-nums; word-break: break-all; }
  .accent { color: #67e8f9; }
  footer { margin-top: 30px; color: #7f91b4; font-size: 13px; line-height: 1.7; }
  code { background: rgba(255, 255, 255, 0.09); padding: 2px 7px; border-radius: 6px; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>🚀 demo-app <span class="live"><span class="dot"></span>LIVE</span></h1>
      <div class="sub">GitOps-managed on kind · Traefik ingress · Argo CD sync</div>
    </div>
    <div class="pill">__VERSION__</div>
  </header>

  <div class="bar"><i></i></div>

  <div class="grid">
    <div class="card"><div class="label">Pod</div><div class="value accent" id="pod">__POD__</div></div>
    <div class="card"><div class="label">Node</div><div class="value" id="node">__NODE__</div></div>
    <div class="card"><div class="label">Namespace</div><div class="value" id="namespace">__NS__</div></div>
    <div class="card"><div class="label">Pod IP</div><div class="value" id="pod_ip">__IP__</div></div>
    <div class="card"><div class="label">Uptime</div><div class="value" id="uptime">__UPTIME__s</div></div>
    <div class="card"><div class="label">Requests served</div><div class="value" id="requests">__REQUESTS__</div></div>
    <div class="card"><div class="label">Last update</div><div class="value" id="clock">__TIME__</div></div>
    <div class="card"><div class="label">Health</div><div class="value" style="color:#4ade80">READY ✅</div></div>
  </div>

  <footer>
    Live data refreshes every second from <code>/stats</code> · probes still use <code>/health</code><br>
    Source of truth: <code>github.com/Bhagat-Varun/k8s-gitops-demo</code> · image <code>varungucpc007/demo-app:__VERSION__</code>
  </footer>
</div>
<script>
async function refresh() {
  try {
    const response = await fetch('/stats', { cache: 'no-store' });
    const data = await response.json();
    for (const key of ['pod', 'node', 'namespace', 'pod_ip', 'uptime', 'requests', 'time']) {
      const element = document.getElementById(key === 'time' ? 'clock' : key);
      if (element) {
        element.textContent = key === 'uptime' ? data[key] + 's' : data[key];
      }
    }
  } catch (error) {
    /* keep showing last known values if a request fails */
  }
}
setInterval(refresh, 1000);
refresh();
</script>
</body>
</html>
"""


class DemoHandler(BaseHTTPRequestHandler):
    server_version = "demo-app/" + VERSION

    def _send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload, sort_keys=True).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        count_request()
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._json(200, {"status": "ok", "version": VERSION})
        elif path == "/stats":
            self._json(200, stats())
        elif path == "/":
            info = stats()
            html = (
                PAGE.replace("__VERSION__", VERSION)
                .replace("__POD__", info["pod"])
                .replace("__NODE__", info["node"])
                .replace("__NS__", info["namespace"])
                .replace("__IP__", info["pod_ip"])
                .replace("__UPTIME__", str(info["uptime"]))
                .replace("__REQUESTS__", str(info["requests"]))
                .replace("__TIME__", info["time"])
            )
            self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
        else:
            self._json(404, {"error": "not found", "path": path})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), DemoHandler)
    print("demo-app " + VERSION + " listening on 0.0.0.0:" + str(PORT), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
