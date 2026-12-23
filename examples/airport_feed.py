"""Programme FIDS fictif, sur la seule boucle locale. Python standard, sans clé."""
import argparse
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from time import monotonic

SOURCE = Path(__file__).resolve().parents[1] / "fixtures" / "aero-demo-v1.json"
SCENARIOS = ("normal", "gate", "cancelled", "delayed", "retimed", "stale", "unavailable")


def make_server(port=8770, scenario="normal", after=0):
    if scenario not in SCENARIOS or after < 0:
        raise ValueError("Scénario ou délai invalide")
    base = json.loads(SOURCE.read_text(encoding="utf-8"))
    clock = datetime.fromisoformat(base["clock"])
    start = datetime.now(timezone.utc).replace(microsecond=0)
    change = monotonic() + after
    for f in base["flights"]:
        offset = datetime.fromisoformat(f["boarding_at"]) - clock
        f["boarding_at"] = (start + offset).isoformat()
        f["id"] = f"sim.{start:%Y%m%d}.{f['code']}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass  # Aucun journal de requêtes.

        def do_GET(self):
            if self.path != "/departures":
                self.send_error(404)
                return
            mode = scenario if monotonic() >= change else "normal"
            if mode == "unavailable":
                self.send_error(503)
                return
            stamp = datetime.now(timezone.utc)
            flights = [dict(f) for f in base["flights"]]
            selected = next(f for f in flights if f["code"] == "RX101")
            if mode == "stale":
                stamp -= timedelta(minutes=5)
            elif mode == "gate":
                selected["gate_id"] = "gate.B04"
            elif mode in {"cancelled", "delayed"}:
                selected.update(state=mode.upper(), gate_id=None)
            elif mode == "retimed":
                selected["boarding_at"] = (datetime.fromisoformat(selected["boarding_at"])
                                           + timedelta(minutes=25)).isoformat()
            revision = int(start.timestamp()) * 1000 + SCENARIOS.index(mode)
            payload = json.dumps(dict(as_of=stamp.isoformat(), revision=revision, flights=flights)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--scenario", choices=SCENARIOS, default="normal")
    parser.add_argument("--after", type=int, default=0, help="Secondes avant la bascule")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.after < 0:
        parser.error("Vérifiez le port et le délai.")
    with make_server(args.port, args.scenario, args.after) as server:
        print(f"Simulation · http://127.0.0.1:{args.port}/departures · {args.scenario}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
