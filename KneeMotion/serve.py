"""Local-only KneeMotion bench server. No external dependencies."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import webbrowser

ROUTES = {
    "/": ("index.html", "text/html"),
    "/analysis.js": ("analysis.js", "text/javascript"),
    "/dashboard.js": ("dashboard.js", "text/javascript"),
    "/serial.js": ("serial.js", "text/javascript"),
    "/screening.js": ("screening.js", "text/javascript"),
}
BASE = Path(__file__).resolve().parent


def load_assets():
    return {route: ((BASE / name).read_bytes(), mime)
            for route, (name, mime) in ROUTES.items()}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.serve_asset(True)

    def do_HEAD(self):
        self.serve_asset(False)

    def serve_asset(self, include_body):
        if self.headers.get("Host") != self.server.expected_host:
            self.send_error(400, "Use the launch URL printed in the terminal")
            return
        asset = self.server.assets.get(self.path)
        if asset is None:
            self.send_error(404)
            return
        data, mime = asset
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if include_body:
            self.wfile.write(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="Local port (0 chooses a free one)")
    parser.add_argument("--no-browser", action="store_true", help="Print URL without opening it")
    parser.add_argument("--check", action="store_true", help="Check required dashboard files and exit")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be from 0 to 65535")
    try:
        assets = load_assets()
        if not all(data for data, _ in assets.values()):
            raise ValueError("A required dashboard file is empty")
    except (OSError, ValueError) as exc:
        print(f"KneeMotion files are incomplete: {exc}. Extract the full folder and try again.", file=sys.stderr)
        return 1
    if args.check:
        print("KneeMotion dashboard files found. Hardware has not been checked.")
        return 0
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as exc:
        print(f"Cannot start KneeMotion on local port {args.port}: {exc}. "
              "Close the other server or run serve.py --port 0.", file=sys.stderr)
        return 1
    with server:
        server.expected_host = f"127.0.0.1:{server.server_port}"
        server.assets = assets
        url = f"http://{server.expected_host}/"
        print(f"Open {url} in desktop Chrome or Edge. Ctrl+C stops the server.", flush=True)
        if not args.no_browser:
            try:
                opened = webbrowser.open(url)
            except (OSError, webbrowser.Error):
                opened = False
            if not opened:
                print("Open the URL manually if no browser tab appeared.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
