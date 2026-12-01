import argparse
import json
import sys
from urllib.parse import urlparse

from . import checks, logalert


def run_diag(args) -> int:
    u = urlparse(args.url)
    host = u.hostname
    port = u.port or (443 if u.scheme == "https" else 80)
    results = [checks.check_dns(host), checks.check_tcp(host, port, name="tcp-service"),
               checks.check_http(args.url, max_ms=args.max_ms)]
    if u.scheme == "https":
        results.append(checks.check_tls(host, port, warn_days=args.tls_warn_days))
    if args.db_host:
        results.append(checks.check_tcp(args.db_host, args.db_port, name="tcp-postgres"))
    if args.logs:
        with open(args.logs) as f:
            r = logalert.scan(f, args.error_threshold)
        results.append({"name": "logs", "ok": r["ok"], "detail": "; ".join(r["alerts"]) or "no alerts", "ms": None})
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(f"[{'OK' if r['ok'] else 'FAIL':4}] {r['name']:13} {r['detail']}")
    return 0 if all(r["ok"] for r in results) else 1


def run_logs(args) -> int:
    with open(args.file) as f:
        r = logalert.scan(f, args.error_threshold, args.slow_ms)
    print(json.dumps(r, indent=2))
    return 0 if r["ok"] else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="cloudpulse", description="Self-service diagnostics for a service and its dependencies.")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("diag", help="DNS, TCP, HTTP latency, TLS expiry, optional Postgres port and log scan")
    d.add_argument("url")
    d.add_argument("--db-host")
    d.add_argument("--db-port", type=int, default=5432)
    d.add_argument("--logs", help="JSON-lines log file to scan")
    d.add_argument("--max-ms", type=float, default=500.0)
    d.add_argument("--tls-warn-days", type=int, default=14)
    d.add_argument("--error-threshold", type=int, default=5)
    d.add_argument("--json", action="store_true")
    d.set_defaults(fn=run_diag)
    l = sub.add_parser("logs", help="scan a JSON-lines log file and print alerts")
    l.add_argument("file")
    l.add_argument("--error-threshold", type=int, default=5)
    l.add_argument("--slow-ms", type=float, default=1000.0)
    l.set_defaults(fn=run_logs)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
