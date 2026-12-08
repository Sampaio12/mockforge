"""Command line: mockforge serve | validate | test | init"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

from .config import Config, ConfigError
from .contract import run_contract
from .server import MockServer

SAMPLE = {
    "name": "demo-api", "port": 8080,
    "routes": [
        {"method": "GET", "path": "/health", "body": {"status": "ok"}},
        {"method": "GET", "path": "/users/{id}", "body": {"id": "{{params.id}}", "name": "Ada"}},
        {"method": "POST", "path": "/users", "status": 201, "body": {"created": True, "name": "{{body.name}}"}},
    ],
}

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="mockforge", description="Local API mock server + contract tests (stdlib only)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_serve = sub.add_parser("serve", help="serve mocks from a config file")
    p_serve.add_argument("config"); p_serve.add_argument("--port", type=int); p_serve.add_argument("--host")
    p_val = sub.add_parser("validate", help="validate a config file")
    p_val.add_argument("config")
    p_test = sub.add_parser("test", help="run a contract file against a base_url API")
    p_test.add_argument("contract")
    p_init = sub.add_parser("init", help="write a starter config")
    p_init.add_argument("path", nargs="?", default="mockforge.json")
    args = parser.parse_args(argv)

    try:
        if args.cmd == "init":
            Path(args.path).write_text(json.dumps(SAMPLE, indent=2) + "\n", encoding="utf-8")
            print(f"Wrote starter config to {args.path}"); return 0
        if args.cmd == "validate":
            cfg = Config.load(args.config)
            print(f"OK: {cfg.name} — {len(cfg.routes)} route(s) on {cfg.host}:{cfg.port}"); return 0
        if args.cmd == "serve":
            cfg = Config.load(args.config)
            server = MockServer(cfg)
            httpd = server.serve(host=args.host, port=args.port)
            host, port = httpd.server_address[:2]
            print(f"MockForge '{cfg.name}' serving {len(cfg.routes)} route(s) at http://{host}:{port} (Ctrl+C to stop)")
            try: httpd.serve_forever()
            except KeyboardInterrupt: pass
            finally: server.stop()
            return 0
        if args.cmd == "test":
            report = run_contract(args.contract)
            print(report.summary()); return 0 if report.ok else 1
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr); return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
