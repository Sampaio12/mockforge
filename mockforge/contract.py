"""Contract-test runner: replay expectations against a live (or in-process) API.

A contract file is JSON: {"base_url": "...", "cases": [ {name, method, path,
json?, expect_status, expect_json? (subset match), expect_schema?} ]}.
With no base_url the cases run against an in-process MockServer built from a
sibling "mock" config, which makes contracts self-checking in CI.
"""
from __future__ import annotations
import json, urllib.request, urllib.error
from dataclasses import dataclass, field
from pathlib import Path

from .schema import validate

@dataclass
class CaseResult:
    name: str
    passed: bool
    detail: str = ""

@dataclass
class Report:
    results: list = field(default_factory=list)
    @property
    def passed(self) -> int: return sum(r.passed for r in self.results)
    @property
    def total(self) -> int: return len(self.results)
    @property
    def ok(self) -> bool: return self.passed == self.total
    def summary(self) -> str:
        lines = [f"{'PASS' if r.passed else 'FAIL'}  {r.name}" + (f" — {r.detail}" if r.detail and not r.passed else "")
                 for r in self.results]
        lines.append(f"{self.passed}/{self.total} contract cases passed")
        return "\n".join(lines)

def subset_match(expected, actual) -> bool:
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(k in actual and subset_match(v, actual[k]) for k, v in expected.items())
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) >= len(expected) and all(subset_match(e, a) for e, a in zip(expected, actual))
    return expected == actual

def check_case(case: dict, status: int, payload) -> CaseResult:
    name = case.get("name", f"{case.get('method','GET')} {case.get('path','/')}")
    expected_status = int(case.get("expect_status", 200))
    if status != expected_status:
        return CaseResult(name, False, f"status {status} != expected {expected_status}")
    if "expect_json" in case and not subset_match(case["expect_json"], payload):
        return CaseResult(name, False, f"body {payload!r} does not contain {case['expect_json']!r}")
    if "expect_schema" in case:
        errors = validate(payload, case["expect_schema"])
        if errors:
            return CaseResult(name, False, "; ".join(errors))
    return CaseResult(name, True)

def run_contract(contract_path: str | Path, transport=None) -> Report:
    data = json.loads(Path(contract_path).read_text(encoding="utf-8"))
    report = Report()
    for case in data.get("cases", []):
        method = case.get("method", "GET").upper()
        path = case["path"]
        body = json.dumps(case["json"]).encode() if "json" in case else None
        if transport is not None:
            status, payload = transport(method, path, body)
        else:
            base = data.get("base_url", "").rstrip("/")
            req = urllib.request.Request(base + path, data=body, method=method,
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    status, raw = resp.status, resp.read()
            except urllib.error.HTTPError as exc:
                status, raw = exc.code, exc.read()
            try: payload = json.loads(raw) if raw else None
            except json.JSONDecodeError: payload = raw.decode("utf-8", "replace")
        report.results.append(check_case(case, status, payload))
    return report
