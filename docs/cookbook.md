# Cookbook

## Simulate a flaky payment provider

```json
{ "method": "POST", "path": "/payments", "fail_rate": 0.4, "fail_status": 503,
  "body": { "payment_id": "{{uuid}}", "status": "approved" } }
```

Run your client's retry logic against it and watch the journal:
`curl http://127.0.0.1:8080/__mockforge/requests`.

## Echo an auth header (check your client sends it)

```json
{ "method": "GET", "path": "/me", "body": { "token_seen": "{{headers.authorization}}" } }
```

If `token_seen` comes back empty, the placeholder stays visible — your client
forgot the header.

## Slow endpoint for loading-state UI work

```json
{ "method": "GET", "path": "/dashboard", "delay_ms": 2000, "body": { "widgets": [] } }
```

## One route, different answers per request body

Define two routes for the same path with different `match_body` values; the
first matching body wins, and a body that matches neither returns
`404 {"error": "body_mismatch", ...}` so the mistake is explicit.

## Contract-test a real staging API

Point `base_url` in the contract file at a staging environment **you own or are
authorised to test**, keep the same cases, and run `mockforge test` in CI. The
same contract that passed against the mock now guards the real implementation.
