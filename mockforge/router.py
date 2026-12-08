"""Tiny path router supporting {param} segments and a trailing * wildcard."""
from __future__ import annotations
import re

def compile_path(pattern: str):
    parts = [p for p in pattern.strip("/").split("/") if p != ""]
    regex, names = [], []
    for part in parts:
        if part == "*":
            regex.append(r"(?P<wildcard>.*)"); names.append("wildcard")
        elif part.startswith("{") and part.endswith("}"):
            name = part[1:-1]
            if not name.isidentifier():
                raise ValueError(f"invalid path param: {part}")
            regex.append(f"(?P<{name}>[^/]+)"); names.append(name)
        else:
            regex.append(re.escape(part))
    body = "/".join(regex)
    return re.compile(rf"^/{body}$" if body else r"^/$"), names

class Router:
    def __init__(self):
        self._routes = []  # (method, compiled, names, route)

    def add(self, route):
        compiled, names = compile_path(route.path)
        self._routes.append((route.method, compiled, names, route))
        return route

    def match(self, method: str, path: str):
        """Return (route, params) or (None, {}). Method mismatch on an existing path -> '405' sentinel."""
        path_matched = False
        for m, compiled, _names, route in self._routes:
            hit = compiled.match(path)
            if hit:
                if m == method.upper():
                    return route, hit.groupdict()
                path_matched = True
        return ("405" if path_matched else None), {}
