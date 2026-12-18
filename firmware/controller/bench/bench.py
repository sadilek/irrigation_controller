#!/usr/bin/env python3
"""Test bench in the browser for the controller: its valve supervisor and four simulated valve nodes.

Starts the bench program (bench.cpp), which runs the supervisor of the ESPHome component and the
valve nodes' own firmware core on one simulated cable in real time, and serves a page with the six
valve switches as Home Assistant has them, the relay, every node's outputs and a set of faults to
inject. `make controller-bench` builds the program and starts this.

Only the standard library is used.
"""

import argparse
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROGRAM = HERE.parents[2] / "build" / "controller" / "firmware" / "bench"
COMMANDS = ("open", "close", "service", "short", "wire", "dead", "mute", "restart", "transformer", "weld", "speed")


class Bench:
    def __init__(self):
        if not PROGRAM.exists():
            sys.exit(f"{PROGRAM} is missing: run `make controller-bench`, which builds it")
        self.lock = threading.Lock()
        self.state = None
        self.events = []
        self.program = subprocess.Popen(
            [str(PROGRAM)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1
        )
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        for line in self.program.stdout:
            state = json.loads(line)
            with self.lock:
                self.note_changes(self.state, state)
                self.state = state

    def event(self, t: float, text: str):
        self.events.append(f"{t:7.1f} s  {text}")
        del self.events[:-60]

    def note_changes(self, old, new):
        """The log under the page: what changed between two reports."""
        t = new["t"]
        if old is None:
            self.event(t, "controller started")
            return
        if new["state"] != old["state"]:
            self.event(t, f"controller: {new['state']}")
        if new["relay"] != old["relay"]:
            self.event(t, "relay " + ("closed: 24 VAC on the cable" if new["relay"] else "open: no 24 VAC on the cable"))
        if new["faults"] != old["faults"]:
            self.event(t, f"message: {new['fault']}")
        for node_old, node_new in zip(old["nodes"], new["nodes"]):
            for o, (out_old, out_new) in enumerate(zip(node_old["outputs"], node_new["outputs"]), 1):
                if out_new["watering"] != out_old["watering"]:
                    verb = "waters" if out_new["watering"] else "stops watering"
                    self.event(t, f"node {node_new['address']} output {o} {verb}")
            if node_new["online"] != node_old["online"]:
                self.event(t, f"node {node_new['address']} " + ("answers" if node_new["online"] else "is silent"))

    def send(self, command: str):
        if command.split(" ")[0] not in COMMANDS:
            raise ValueError(command)
        with self.lock:
            if self.state is not None and not command.startswith("speed"):
                self.event(self.state["t"], f"bench: {command}")
            self.program.stdin.write(command + "\n")
            self.program.stdin.flush()

    def snapshot(self) -> dict:
        with self.lock:
            return {"state": self.state, "events": self.events[-40:]}


def handler(bench: Bench):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, body: bytes, content_type: str):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/state":
                self.reply(json.dumps(bench.snapshot()).encode(), "application/json")
            elif self.path == "/":
                self.reply((HERE / "bench.html").read_bytes(), "text/html; charset=utf-8")
            else:
                self.send_error(404)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            try:
                bench.send(str(json.loads(self.rfile.read(length))["command"]))
            except (ValueError, KeyError, TypeError):
                self.send_error(400)
                return
            self.reply(b"{}", "application/json")

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--http-port", type=int, default=8486)
    args = parser.parse_args()
    bench = Bench()
    server = ThreadingHTTPServer(("127.0.0.1", args.http_port), handler(bench))
    print(f"controller test bench: http://127.0.0.1:{args.http_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bench.program.terminate()


if __name__ == "__main__":
    main()
