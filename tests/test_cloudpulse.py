import json
import threading
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from cloudpulse import checks, cli, logalert
from loadtest import harness

ROOT = Path(__file__).resolve().parent.parent


class OK(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 500)
        self.end_headers()
        self.wfile.write(b"x")

    def log_message(self, *a):
        pass


def serve():
    srv = HTTPServer(("127.0.0.1", 0), OK)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class ChecksTest(unittest.TestCase):
    def test_days_until_expiry(self):
        now = datetime(2027, 1, 1, tzinfo=timezone.utc)
        d = checks.days_until_expiry("Jan 11 00:00:00 2027 GMT", now)
        self.assertAlmostEqual(d, 10.0, places=3)

    def test_expired_is_negative(self):
        now = datetime(2027, 1, 12, tzinfo=timezone.utc)
        self.assertLess(checks.days_until_expiry("Jan 11 00:00:00 2027 GMT", now), 0)

    def test_http_ok_and_failure(self):
        srv = serve()
        port = srv.server_address[1]
        self.assertTrue(checks.check_http(f"http://127.0.0.1:{port}/health")["ok"])
        self.assertFalse(checks.check_http(f"http://127.0.0.1:{port}/boom")["ok"])
        srv.shutdown()

    def test_tcp_open_and_closed(self):
        srv = serve()
        port = srv.server_address[1]
        self.assertTrue(checks.check_tcp("127.0.0.1", port)["ok"])
        srv.shutdown()
        srv.server_close()
        self.assertFalse(checks.check_tcp("127.0.0.1", port, timeout=0.5)["ok"])

    def test_dns_localhost(self):
        self.assertTrue(checks.check_dns("localhost")["ok"])


class LogAlertTest(unittest.TestCase):
    def lines(self, errors, slow=0):
        out = [json.dumps({"level": "info", "msg": "ok", "duration_ms": 5}) for _ in range(10)]
        out += [json.dumps({"level": "error", "msg": "db timeout"}) for _ in range(errors)]
        out += [json.dumps({"level": "info", "msg": "slow", "duration_ms": 2500}) for _ in range(slow)]
        out.append("not json")
        return out

    def test_no_alert_below_threshold(self):
        r = logalert.scan(self.lines(2))
        self.assertTrue(r["ok"])
        self.assertEqual(r["unparsable"], 1)

    def test_error_alert(self):
        r = logalert.scan(self.lines(9))
        self.assertFalse(r["ok"])
        self.assertIn("db timeout", r["alerts"][0])

    def test_slow_alert(self):
        r = logalert.scan(self.lines(0, slow=6))
        self.assertFalse(r["ok"])
        self.assertEqual(r["slow_requests"], 6)


class LoadHarnessTest(unittest.TestCase):
    def test_percentile(self):
        self.assertEqual(harness.percentile([1, 2, 3, 4, 5], 50), 3)
        self.assertIsNone(harness.percentile([], 50))

    def test_run_against_local_server(self):
        srv = serve()
        r = harness.run(f"http://127.0.0.1:{srv.server_address[1]}/health", requests=40, workers=4)
        srv.shutdown()
        self.assertEqual(r["errors"], 0)
        self.assertLessEqual(r["p50_ms"], r["p95_ms"])

    def test_errors_counted(self):
        srv = serve()
        r = harness.run(f"http://127.0.0.1:{srv.server_address[1]}/boom", requests=10, workers=2)
        srv.shutdown()
        self.assertEqual(r["errors"], 10)


class CliTest(unittest.TestCase):
    def test_diag_exit_codes(self):
        srv = serve()
        port = srv.server_address[1]
        self.assertEqual(cli.main(["diag", f"http://127.0.0.1:{port}/health"]), 0)
        self.assertEqual(cli.main(["diag", f"http://127.0.0.1:{port}/boom"]), 1)
        srv.shutdown()


class ManifestTest(unittest.TestCase):
    def test_k8s_manifests_parse(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("pyyaml not installed")
        for f in (ROOT / "k8s").glob("*.yaml"):
            doc = yaml.safe_load(f.read_text())
            self.assertIn("kind", doc, f.name)


if __name__ == "__main__":
    unittest.main()
