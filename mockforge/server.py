"""HTTP mock server built on http.server (ThreadingHTTPServer)."""
from __future__ import annotations
import json, random, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .config import Config
from .journal import Entry, Journal
from .router import Router
from .templating import render_body

class MockServer:
    def __init__(self, config: Config, journal: Journal | None = None, rng=None):
        self.config = config
        self.journal = journal or Journal()
        self.router = Router()
        for route in config.routes:
            self.router.add(route)
        self._rng = rng or random.Random()
        self._httpd: ThreadingHTTPServer | None = None

    # -- request handling -------------------------------------------------
    def handle(self, method: str, raw_path: str, headers: dict, raw_body: bytes):
        """Pure handler (no sockets) so it can be unit-tested directly.
        Returns (status, headers_dict, body_bytes)."""
        parsed = urlparse(raw_path)
        path = parsed.path or "/"
        query = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}
        try:
            body_json = json.loads(raw_body) if raw_body else None
        except json.JSONDecodeError:
            body_json = None

        # Built-in admin endpoints
        if path == "/__mockforge/health":
            return self._reply(200, {"status": "ok", "routes": len(self.config.routes)}, method, path, query, headers, raw_body)
        if path == "/__mockforge/requests":
            entries = [e.__dict__ for e in self.journal.all()]
            return self._raw(200, {"count": len(entries), "requests": entries}, method, path, query, headers, raw_body, record=False)

        route, params = self.router.match(method, path)
        if route == "405":
            return self._reply(405, {"error": "method_not_allowed", "path": path}, method, path, query, headers, raw_body)
        if route is None:
            return self._reply(404, {"error": "no_mock_defined", "method": method, "path": path}, method, path, query, headers, raw_body)

        if route.match_body and isinstance(body_json, dict):
            mismatched = {k: v for k, v in route.match_body.items() if body_json.get(k) != v}
            if mismatched:
                return self._reply(404, {"error": "body_mismatch", "expected": route.match_body},
                                   method, path, query, headers, raw_body)
        if route.delay_ms:
            time.sleep(route.delay_ms / 1000.0)
        status = route.status
        if route.fail_rate and self._rng.random() < route.fail_rate:
            status = route.fail_status
        ctx = {"params": params, "query": query,
               "headers": {k.lower().replace("-", "_"): v for k, v in headers.items()},
               "body": body_json if isinstance(body_json, dict) else {}}
        payload = render_body(route.body if route.body is not None else {}, ctx)
        return self._raw(status, payload, method, path, query, headers, raw_body,
                         extra_headers=route.headers, already_text=True)

    def _reply(self, status, obj, method, path, query, headers, raw_body):
        return self._raw(status, obj, method, path, query, headers, raw_body)

    def _raw(self, status, payload, method, path, query, headers, raw_body,
             extra_headers=None, already_text=False, record=True):
        text = payload if already_text else json.dumps(payload, ensure_ascii=False)
        out = {"Content-Type": "application/json; charset=utf-8"}
        if self.config.cors:
            out["Access-Control-Allow-Origin"] = "*"
        if extra_headers:
            out.update(extra_headers)
        if record:
            self.journal.record(Entry(method=method.upper(), path=path, status=status,
                                      query=query, headers=dict(headers),
                                      body=raw_body.decode("utf-8", "replace")[:4096]))
        return status, out, text.encode("utf-8")

    # -- socket serving ----------------------------------------------------
    def make_handler(self):
        server = self
        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def _go(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                status, headers, body = server.handle(self.command, self.path, dict(self.headers), raw)
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _go
            def log_message(self, *args):  # keep test/CLI output clean
                pass
        return Handler

    def serve(self, host: str | None = None, port: int | None = None):
        self._httpd = ThreadingHTTPServer((host or self.config.host, port or self.config.port), self.make_handler())
        return self._httpd

    def start_background(self):
        httpd = self.serve()
        import threading
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return httpd

    def stop(self):
        if self._httpd:
            self._httpd.shutdown(); self._httpd.server_close(); self._httpd = None
