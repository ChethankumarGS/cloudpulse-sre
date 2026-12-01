"""Small HTTP load harness: N workers hit a URL for a fixed number of requests.

Reports throughput, error rate and p50/p95/p99 latency. Standard library only.
Usage: python -m loadtest.harness http://localhost:8080/health --requests 500 --workers 20 --max-p95-ms 300
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def percentile(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p / 100.0
    lo, hi = int(k), min(int(k) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def one(url, timeout):
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            ok = 200 <= r.status < 400
    except (urllib.error.URLError, OSError):
        ok = False
    return ok, (time.perf_counter() - t0) * 1000.0


def run(url, requests=200, workers=10, timeout=5.0):
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(lambda _: one(url, timeout), range(requests)))
    elapsed = time.perf_counter() - t0
    lat = sorted(ms for ok, ms in res if ok)
    errors = sum(1 for ok, _ in res if not ok)
    return {
        "requests": requests, "workers": workers, "errors": errors,
        "error_rate": errors / requests, "rps": requests / elapsed,
        "p50_ms": percentile(lat, 50), "p95_ms": percentile(lat, 95), "p99_ms": percentile(lat, 99),
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("--requests", type=int, default=200)
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--max-p95-ms", type=float, default=None)
    p.add_argument("--max-error-rate", type=float, default=0.01)
    a = p.parse_args(argv)
    r = run(a.url, a.requests, a.workers)
    print(json.dumps(r, indent=2))
    bad = r["error_rate"] > a.max_error_rate or (a.max_p95_ms is not None and (r["p95_ms"] or 1e9) > a.max_p95_ms)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
