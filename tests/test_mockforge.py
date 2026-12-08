import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mockforge.config import Config, ConfigError
from mockforge.router import Router, compile_path
from mockforge.templating import render, render_body
from mockforge.schema import validate
from mockforge.journal import Journal, Entry
from mockforge.server import MockServer
from mockforge.contract import check_case, subset_match, run_contract, Report
from mockforge.cli import main

def make_server(**kw):
    cfg = Config.from_dict({"name": "t", "routes": [
        {"method": "GET", "path": "/users/{id}", "body": {"id": "{{params.id}}", "kind": "user"}},
        {"method": "POST", "path": "/users", "status": 201, "body": {"name": "{{body.name}}"}},
        {"method": "GET", "path": "/search", "body": {"q": "{{query.q}}"}},
        {"method": "GET", "path": "/slow", "delay_ms": 1, "body": {"ok": True}},
        {"method": "GET", "path": "/files/*", "body": {"path": "{{params.wildcard}}"}},
        {"method": "POST", "path": "/orders", "match_body": {"type": "book"}, "body": {"ok": True}},
    ]})
    return MockServer(cfg, **kw)

class ConfigTests(unittest.TestCase):
    def test_loads_routes(self):
        cfg = Config.from_dict({"routes": [{"method": "get", "path": "/a"}]})
        self.assertEqual(cfg.routes[0].method, "GET"); self.assertEqual(cfg.port, 8080)
    def test_bad_path_rejected(self):
        with self.assertRaises(ConfigError):
            Config.from_dict({"routes": [{"method": "GET", "path": "no-slash"}]})
    def test_bad_fail_rate_rejected(self):
        with self.assertRaises(ConfigError):
            Config.from_dict({"routes": [{"method": "GET", "path": "/a", "fail_rate": 2}]})
    def test_missing_file(self):
        with self.assertRaises(ConfigError): Config.load("/nonexistent/x.json")

class RouterTests(unittest.TestCase):
    def test_param_match(self):
        _, names = compile_path("/users/{id}/posts/{post_id}")
        self.assertEqual(names, ["id", "post_id"])
    def test_no_match(self):
        s = make_server(); route, _ = s.router.match("GET", "/nope"); self.assertIsNone(route)
    def test_method_mismatch_is_405(self):
        s = make_server(); route, _ = s.router.match("DELETE", "/users/1"); self.assertEqual(route, "405")

class TemplatingTests(unittest.TestCase):
    def test_params_and_query(self):
        out = render({"a": "{{params.id}}", "b": "{{query.q}}"}, {"params": {"id": "7"}, "query": {"q": "x"}})
        self.assertEqual(out, {"a": "7", "b": "x"})
    def test_unknown_left_untouched(self):
        self.assertEqual(render("{{nope.x}}", {}), "{{nope.x}}")
    def test_uuid_placeholder(self):
        self.assertEqual(len(render("{{uuid}}", {})), 36)
    def test_render_body_json(self):
        self.assertEqual(json.loads(render_body({"n": 1}, {})), {"n": 1})

class SchemaTests(unittest.TestCase):
    SCHEMA = {"type": "object", "required": ["id", "name"],
              "properties": {"id": {"type": "integer", "minimum": 1},
                             "name": {"type": "string", "minLength": 2},
                             "tags": {"type": "array", "items": {"type": "string"}}},
              "additionalProperties": False}
    def test_valid(self): self.assertEqual(validate({"id": 1, "name": "Ada", "tags": ["a"]}, self.SCHEMA), [])
    def test_missing_required(self): self.assertTrue(validate({"id": 1}, self.SCHEMA))
    def test_wrong_type(self): self.assertTrue(validate({"id": "x", "name": "Ada"}, self.SCHEMA))
    def test_minimum(self): self.assertTrue(validate({"id": 0, "name": "Ada"}, self.SCHEMA))
    def test_additional_property(self): self.assertTrue(validate({"id": 1, "name": "Ada", "zz": 1}, self.SCHEMA))
    def test_enum_and_pattern(self):
        self.assertTrue(validate("c", {"enum": ["a", "b"]}))
        self.assertTrue(validate("abc", {"type": "string", "pattern": "^[0-9]+$"}))
        self.assertEqual(validate("123", {"type": "string", "pattern": "^[0-9]+$"}), [])
    def test_bool_is_not_integer(self): self.assertTrue(validate(True, {"type": "integer"}))

class JournalTests(unittest.TestCase):
    def test_record_filter_clear(self):
        j = Journal(max_entries=2)
        for i in range(3): j.record(Entry("GET", f"/p{i}", 200))
        self.assertEqual(len(j), 2)
        self.assertEqual(len(j.filter(path_prefix="/p")), 2)
        j.clear(); self.assertEqual(len(j), 0)

class ServerTests(unittest.TestCase):
    def setUp(self): self.s = make_server()
    def call(self, m, p, body=None, headers=None):
        raw = json.dumps(body).encode() if body is not None else b""
        status, _h, payload = self.s.handle(m, p, headers or {}, raw)
        return status, json.loads(payload)
    def test_get_with_param(self):
        status, body = self.call("GET", "/users/42"); self.assertEqual((status, body["id"]), (200, "42"))
    def test_post_created_and_template(self):
        status, body = self.call("POST", "/users", {"name": "Grace"}); self.assertEqual((status, body["name"]), (201, "Grace"))
    def test_query_template(self):
        _s, body = self.call("GET", "/search?q=python"); self.assertEqual(body["q"], "python")
    def test_wildcard(self):
        _s, body = self.call("GET", "/files/a/b.txt"); self.assertEqual(body["path"], "a/b.txt")
    def test_404_and_405(self):
        self.assertEqual(self.call("GET", "/missing")[0], 404)
        self.assertEqual(self.call("DELETE", "/users/1")[0], 405)
    def test_health_endpoint(self):
        status, body = self.call("GET", "/__mockforge/health"); self.assertEqual(body["status"], "ok")
    def test_match_body(self):
        self.assertEqual(self.call("POST", "/orders", {"type": "book"})[0], 200)
        self.assertEqual(self.call("POST", "/orders", {"type": "pen"})[0], 404)
    def test_journal_records_requests(self):
        self.call("GET", "/users/1"); self.assertGreaterEqual(len(self.s.journal), 1)
    def test_chaos_fail_rate(self):
        import random
        cfg = Config.from_dict({"routes": [{"method": "GET", "path": "/boom", "fail_rate": 1.0, "fail_status": 503, "body": {}}]})
        s = MockServer(cfg, rng=random.Random(0))
        status, _h, _b = s.handle("GET", "/boom", {}, b""); self.assertEqual(status, 503)

class ContractTests(unittest.TestCase):
    def test_subset_match(self):
        self.assertTrue(subset_match({"a": {"b": 1}}, {"a": {"b": 1, "c": 2}}))
        self.assertFalse(subset_match({"a": 2}, {"a": 1}))
    def test_check_case_status(self):
        self.assertFalse(check_case({"name": "x", "expect_status": 200}, 500, {}).passed)
        self.assertTrue(check_case({"name": "x", "expect_status": 200}, 200, {}).passed)
    def test_check_case_schema(self):
        case = {"name": "s", "expect_schema": {"type": "object", "required": ["id"]}}
        self.assertFalse(check_case(case, 200, {}).passed)
        self.assertTrue(check_case(case, 200, {"id": 1}).passed)
    def test_run_contract_with_transport(self):
        p = Path(__file__).parent / "_contract_tmp.json"
        p.write_text(json.dumps({"cases": [{"name": "c1", "method": "GET", "path": "/x", "expect_status": 200, "expect_json": {"ok": True}}]}))
        try:
            report = run_contract(p, transport=lambda m, path, body: (200, {"ok": True, "extra": 1}))
            self.assertTrue(report.ok); self.assertIn("1/1", report.summary())
        finally: p.unlink()
    def test_report_counts(self):
        r = Report(results=[]); self.assertEqual((r.passed, r.total, r.ok), (0, 0, True))

class CliTests(unittest.TestCase):
    def test_init_and_validate(self, tmp=None):
        import tempfile, os
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.json")
            self.assertEqual(main(["init", path]), 0)
            self.assertEqual(main(["validate", path]), 0)
            self.assertEqual(main(["validate", os.path.join(d, "missing.json")]), 2)

if __name__ == "__main__":
    unittest.main()
