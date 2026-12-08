"""Minimal {{ placeholder }} rendering for mock response bodies.

Placeholders: {{params.id}}, {{query.q}}, {{headers.x_token}}, {{body.name}},
{{now}} (ISO-8601 UTC), {{uuid}} and {{random_int}}.
Unknown placeholders are left untouched so typos are visible in responses.
"""
from __future__ import annotations
import json, re, uuid
from datetime import datetime, timezone
from random import randint

_PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z0-9_\.]+)\s*\}\}")

def _lookup(expr: str, ctx: dict):
    if expr == "now":
        return datetime.now(timezone.utc).isoformat()
    if expr == "uuid":
        return str(uuid.uuid4())
    if expr == "random_int":
        return randint(1, 1_000_000)
    cur = ctx
    for part in expr.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur

def render(value, ctx: dict):
    """Recursively render strings inside dicts/lists/scalars."""
    if isinstance(value, str):
        def repl(m):
            found = _lookup(m.group(1), ctx)
            return m.group(0) if found is None else str(found)
        return _PLACEHOLDER.sub(repl, value)
    if isinstance(value, dict):
        return {k: render(v, ctx) for k, v in value.items()}
    if isinstance(value, list):
        return [render(v, ctx) for v in value]
    return value

def render_body(body, ctx: dict):
    rendered = render(body, ctx)
    return rendered if isinstance(rendered, str) else json.dumps(rendered, ensure_ascii=False)
