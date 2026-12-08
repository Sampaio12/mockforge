# Architecture

MockForge is deliberately layered so each piece is testable without a network:

```
CLI (cli.py)
  ├─ config.py ──► Config / Route dataclasses, strict validation at load time
  ├─ server.py ──► MockServer
  │     ├─ router.py      path patterns → compiled regexes, 404 vs 405
  │     ├─ templating.py  {{ placeholder }} rendering against a request context
  │     └─ journal.py     thread-safe ring buffer (+ optional JSONL sink)
  └─ contract.py ─► case checking
        └─ schema.py      JSON-Schema subset validator (shared by contracts)
```

## Key decisions

1. **Pure handler, thin socket layer.** `MockServer.handle(method, path, headers, body)`
   contains all behaviour and returns `(status, headers, bytes)`. The
   `BaseHTTPRequestHandler` adapter only moves bytes. This is why most server
   tests never open a socket — they are fast and deterministic.
2. **Fail fast on config.** Invalid paths, statuses and `fail_rate` values are
   rejected when the config loads, not when the first request arrives.
3. **Chaos is injectable and deterministic in tests.** The server accepts an
   `rng` object; tests seed it (or set `fail_rate: 1.0`) instead of sleeping or
   hoping for randomness.
4. **Unknown template placeholders are left visible** (`{{typo.x}}` stays in the
   response) instead of silently rendering empty strings — misconfigurations
   should be obvious during development.
5. **Standard library only.** `ThreadingHTTPServer` is enough for a local mock;
   avoiding frameworks keeps install friction at zero and the audit surface tiny.
