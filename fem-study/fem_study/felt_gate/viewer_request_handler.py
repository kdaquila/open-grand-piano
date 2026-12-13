import json
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fem_study.felt_gate.stulov_reference import stulov_reference
from fem_study.felt_gate.viewer_record_names import viewer_record_names
from fem_study.felt_gate.viewer_record_text import viewer_record_text

# The viewer's page, served at /.
PAGE_PATH: Path = Path(__file__).with_name("felt_gate_viewer.html")


class ViewerRequestHandler(BaseHTTPRequestHandler):
    """Serves the felt gate's viewer: its page, the list of records, a record, Stulov's drop.

    A class because Python's http.server asks for one (the style guide's exception).
    Routes: / the page; /records the list (viewer_record_names.py); /record?name=... one
    record's text (viewer_record_text.py); /stulov?velocity=...&mass=... his drop
    (stulov_reference.py). Read-only, and served on 127.0.0.1 only (runs/view_felt_gate.py).
    """

    def do_GET(self) -> None:
        """Answer one GET request by its path."""
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if url.path == "/":
            self.send_text(PAGE_PATH.read_text(encoding="utf-8"), "text/html")
        elif url.path == "/records":
            self.send_text(json.dumps(viewer_record_names()), "application/json")
        elif url.path == "/record":
            text = viewer_record_text(query.get("name", [""])[0])
            if text is None:
                self.send_error(404, "no such record")
            else:
                self.send_text(text, "application/x-ndjson")
        elif url.path == "/stulov":
            try:
                velocity = float(query["velocity"][0])
                mass = float(query["mass"][0])
            except KeyError, ValueError:
                self.send_error(400, "velocity and mass, please")
                return
            self.send_text(json.dumps(stulov_reference(velocity, mass, 600)), "application/json")
        else:
            self.send_error(404)

    def send_text(self, text: str, content_type: str) -> None:
        """Send text as a 200 answer that the browser mustn't cache."""
        body = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Keep the terminal quiet: the page polls every few seconds."""
