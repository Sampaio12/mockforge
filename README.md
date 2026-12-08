# MockForge

**A local API mock server and contract-testing toolkit in pure Python — zero dependencies.**

Frontend and mobile teams wait on backends. QA waits on staging. MockForge removes the wait: describe the API you *wish* existed in one JSON file, serve realistic responses in milliseconds, simulate latency and failures, record every request, and lock the behaviour down with contract tests that run in CI.

> 🇧🇷 Versão em português: [README-pt.md](README-pt.md)

## Why this project

- **Zero dependencies** — everything is Python's standard library (`http.server`, `json`, `urllib`). No `pip install` roulette, no supply-chain risk, runs anywhere Python 3.10+ runs.
- **Real engineering, not a toy** — routing with path parameters and wildcards, response templating, a JSON-Schema-subset validator, a thread-safe request journal, chaos controls (delay + failure injection) and a contract-test runner are separate, unit-tested modules.
- **Built for CI** — contract tests exit non-zero on failure and the mock handler is testable in-process, without opening a socket.

## Features

| Area | What you get |
|---|---|
| Routing | `GET /users/{id}`, trailing `*` wildcards, correct `404` / `405` semantics |
| Templating | `{{params.id}}`, `{{query.q}}`, `{{headers.x_token}}`, `{{body.name}}`, `{{now}}`, `{{uuid}}`, `{{random_int}}` |
| Conditional mocks | `match_body` — respond only when the request JSON contains the expected keys/values |
| Chaos | `delay_ms` latency simulation and `fail_rate` / `fail_status` failure injection |
| Journal | Every request recorded (method, path, status, query, headers, body) — inspect at `GET /__mockforge/requests`, optional JSONL file |
| Admin | `GET /__mockforge/health` with route count |
| Contract tests | Status, subset-JSON and schema expectations per case; readable PASS/FAIL report |
| Schema validator | Dependency-free JSON-Schema subset: types, `required`, `enum`, ranges, lengths, `pattern`, `additionalProperties` |
| CORS | Enabled by default so browser frontends can call the mock directly |

## Quick start

```bash
git clone https://github.com/Sampaio12/mockforge.git
cd mockforge

python -m mockforge init                 # writes a starter mockforge.json
python -m mockforge validate mockforge.json
python -m mockforge serve mockforge.json # http://127.0.0.1:8080
```

Try the richer example:

```bash
python -m mockforge serve examples/store-api.json
curl http://127.0.0.1:8080/products/7
curl -X POST http://127.0.0.1:8080/orders -H 'Content-Type: application/json' \
     -d '{"customer": "Ada", "total": 42.5}'
curl http://127.0.0.1:8080/__mockforge/requests   # what did the mock receive?
```

## Contract tests

```bash
# with the store mock running:
python -m mockforge test examples/store-contract.json
# PASS  health is ok
# PASS  product by id echoes id
# PASS  create order returns 201
# PASS  unknown route is 404
# 4/4 contract cases passed
```

Each case can assert the status code, a **subset** of the JSON body (`expect_json`), and/or a **schema** (`expect_schema`). The command exits `1` when any case fails, so it drops straight into GitHub Actions, GitLab CI or a Makefile.

## Configuration reference

```jsonc
{
  "name": "store-api",
  "host": "127.0.0.1",
  "port": 8080,
  "cors": true,
  "routes": [
    { "method": "GET",  "path": "/users/{id}", "status": 200,
      "body": { "id": "{{params.id}}" },
      "headers": { "X-Mock": "yes" },
      "delay_ms": 0, "fail_rate": 0.0, "fail_status": 500,
      "match_body": { "type": "book" } }
  ]
}
```

See [docs/architecture.md](docs/architecture.md) for the module map and design decisions, and [docs/cookbook.md](docs/cookbook.md) for recipes (pagination, auth header checks, simulating a flaky payment provider).

## Project layout

```
mockforge/
  config.py      config loading + validation
  router.py      {param} / wildcard path routing
  templating.py  {{ placeholder }} rendering
  schema.py      JSON-Schema subset validator
  journal.py     thread-safe request journal (+ JSONL)
  server.py      socket server + pure in-process handler
  contract.py    contract-test runner and reporting
  cli.py         serve | validate | test | init
examples/        store API mock + contract file
tests/           34 unit/integration tests (unittest, stdlib only)
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Security notes

MockForge is a **local development tool**. It binds to `127.0.0.1` by default, stores request bodies only in memory (truncated) or in a JSONL file you explicitly choose, and ships with example data only — never put real credentials or production payloads in mock configs you commit.

## Roadmap

- Hot-reload configs on file change
- OpenAPI import (generate mocks from a spec)
- Record-and-replay mode against a staging API you own or are authorised to test

## License

MIT — © Marcelo Sampaio. See [LICENSE](LICENSE).
