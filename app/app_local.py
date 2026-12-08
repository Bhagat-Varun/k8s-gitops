#!/usr/bin/env python3
"""High-priority local command-center page for the standalone container.

Distinct from the GitOps cluster page: bold red/amber, monospaced data,
scanline and ticker effects. /health and /stats stay machine-readable.
"""

import json
import os
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "LOCAL-P1"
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
        "namespace": os.environ.get("POD_NAMESPACE", "local"),
        "pod_ip": os.environ.get("POD_IP", "127.0.0.1"),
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
<title>LOCAL // PRIORITY 1 — demo-app</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body {
    margin: 0; min-height: 100vh; padding: 0;
    font-family: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace;
    color: #f4f4f6;
    background:
      radial-gradient(circle at 85% -10%, rgba(255,45,85,.35) 0%, transparent 55%),
      radial-gradient(circle at 0% 100%, rgba(255,90,31,.22) 0%, transparent 50%),
      #08080a;
  }
  body::before {
    content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 5;
    background: repeating-linear-gradient(0deg, rgba(255,255,255,.022) 0 1px, transparent 1px 4px);
  }
  .shell { max-width: 1120px; margin: 0 auto; padding: 30px 20px 76px; position: relative; z-index: 2; }
  .ticket {
    display: inline-flex; align-items: center; gap: 10px;
    background: #ff2d55; color: #0a0a0a; padding: 7px 14px;
    font-weight: 900; letter-spacing: .18em; font-size: 12px; text-transform: uppercase;
    box-shadow: 0 0 26px rgba(255,45,85,.55);
  }
  .blink { width: 9px; height: 9px; background: #0a0a0a; animation: blink 1s steps(1) infinite; }
  @keyframes blink { 50% { opacity: 0; } }
  h1 {
    font-family: ui-sans-serif, system-ui, sans-serif;
    font-size: clamp(30px, 6vw, 64px); font-weight: 900; letter-spacing: -0.05em;
    text-transform: uppercase; margin: 18px 0 4px; line-height: .95;
  }
  h1 em { font-style: normal; color: #ffd60a; }
  .sub { color: #ff8a5c; font-size: 13px; letter-spacing: .1em; text-transform: uppercase; }
  .rule { height: 12px; margin: 24px 0; border: 2px solid #ff5a1f; background: #171417; }
  .rule i {
    display: block; height: 100%;
    background: repeating-linear-gradient(90deg, #ff2d55 0 18px, #ffd60a 18px 36px);
    background-size: 72px 100%; animation: flow 1.1s linear infinite;
  }
  @keyframes flow { to { background-position: 72px 0; } }
  .hero { display: grid; grid-template-columns: 1.35fr 1fr; gap: 14px; }
  .panel {
    border: 2px solid #ff5a1f; background: rgba(17,16,20,.92);
    padding: 22px; position: relative; overflow: hidden;
  }
  .panel::after {
    content: ""; position: absolute; left: 0; right: 0; height: 40px; top: -40px;
    background: linear-gradient(180deg, transparent, rgba(255,214,10,.16), transparent);
    animation: scan 3.5s linear infinite;
  }
  @keyframes scan { to { transform: translateY(320px); } }
  .label { color: #ff8a5c; font-size: 10px; letter-spacing: .2em; text-transform: uppercase; }
  .big { font-size: clamp(48px, 11vw, 112px); font-weight: 900; color: #ffd60a; line-height: .9; margin-top: 12px; }
  .unit { font-size: 20px; color: #ff5a1f; }
  .status { margin-top: 18px; display: inline-block; border: 2px solid #4ade80; color: #4ade80;
            padding: 6px 12px; font-weight: 900; letter-spacing: .12em; }
  .metric { display: flex; justify-content: space-between; gap: 12px; padding: 11px 0; border-bottom: 1px dashed #3a3338; }
  .metric:last-child { border-bottom: none; }
  .metric span { color: #9b8f99; font-size: 12px; text-transform: uppercase; letter-spacing: .08em; }
  .metric b { color: #fff; font-size: 17px; font-weight: 700; text-align: right; word-break: break-all; }
  .metric b.hot { color: #ffd60a; }
  footer { color: #7d747c; font-size: 11px; margin-top: 22px; letter-spacing: .06em; }
  .ticker {
    position: fixed; left: 0; right: 0; bottom: 0; z-index: 6;
    background: #ffd60a; color: #0a0a0a; border-top: 2px solid #ff2d55;
    overflow: hidden; height: 30px; line-height: 30px; font-weight: 900; font-size: 12px;
  }
  .ticker span { display: inline-block; white-space: nowrap; padding-left: 100%; animation: marquee 20s linear infinite; }
  @keyframes marquee { to { transform: translateX(-100%); } }
</style>
</head>
<body>
<div class="shell">
  <div class="ticket"><span class="blink"></span> Priority 1 · Local node</div>
  <h1>Standby <em>command center</em></h1>
  <div class="sub">Standalone container · port 8000 · NOT GitOps-managed</div>

  <div class="rule"><i></i></div>

  <div class="hero">
    <div class="panel">
      <div class="label">Uptime clock</div>
      <div class="big"><span id="uptime">__UPTIME__</span><span class="unit">s</span></div>
      <div class="status">● SYSTEM ONLINE</div>
    </div>
    <div class="panel">
      <div class="metric"><span>Container</span><b class="hot" id="pod">__POD__</b></div>
      <div class="metric"><span>Host</span><b id="node">__NODE__</b></div>
      <div class="metric"><span>Scope</span><b id="namespace">__NS__</b></div>
      <div class="metric"><span>Address</span><b id="pod_ip">__IP__</b></div>
      <div class="metric"><span>Requests</span><b class="hot" id="requests">__REQUESTS__</b></div>
      <div class="metric"><span>UTC</span><b id="clock">__TIME__</b></div>
    </div>
  </div>

  <footer>BUILD __VERSION__ · HEALTH /health · TELEMETRY /stats · NON-ROOT UID 10001</footer>
</div>
<div class="ticker"><span>PRIORITY 1 // LOCAL CONTAINER // HIGH VISIBILITY // LIVE TELEMETRY // NON-ROOT RUNTIME // PORT 8000 // PRIORITY 1 // LOCAL CONTAINER //</span></div>
<script>
async function refresh() {
  try {
    const r = await fetch('/stats', { cache: 'no-store' });
    const d = await r.json();
    const map = { pod: 'pod', node: 'node', namespace: 'namespace', pod_ip: 'pod_ip',
                  uptime: 'uptime', requests: 'requests', time: 'clock' };
    for (const key in map) {
      const el = document.getElementById(map[key]);
      if (el) { el.textContent = key === 'uptime' ? d[key] + '' : d[key]; }
    }
  } catch (e) { /* keep last values */ }
}
setInterval(refresh, 700);
refresh();
</script>
</body>
</html>
"""


class LocalHandler(BaseHTTPRequestHandler):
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
    server = ThreadingHTTPServer(("0.0.0.0", PORT), LocalHandler)
    print("demo-app " + VERSION + " listening on 0.0.0.0:" + str(PORT), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
