"""Network, TLS, HTTP and TCP checks. Standard library only."""
import socket
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone


def check_dns(host: str) -> dict:
    t0 = time.perf_counter()
    try:
        addrs = sorted({i[4][0] for i in socket.getaddrinfo(host, None)})
        return {"name": "dns", "ok": True, "detail": ",".join(addrs),
                "ms": round((time.perf_counter() - t0) * 1000, 2)}
    except socket.gaierror as e:
        return {"name": "dns", "ok": False, "detail": str(e), "ms": None}


def check_tcp(host: str, port: int, timeout: float = 3.0, name: str = "tcp") -> dict:
    t0 = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
        return {"name": name, "ok": True, "detail": f"{host}:{port} reachable",
                "ms": round((time.perf_counter() - t0) * 1000, 2)}
    except OSError as e:
        return {"name": name, "ok": False, "detail": f"{host}:{port} {e}", "ms": None}


def days_until_expiry(not_after: str, now: datetime = None) -> float:
    """not_after is the format ssl.getpeercert() returns, e.g. 'Jun  1 12:00:00 2027 GMT'."""
    expiry = datetime.fromtimestamp(ssl.cert_time_to_seconds(not_after), tz=timezone.utc)
    now = now or datetime.now(timezone.utc)
    return (expiry - now).total_seconds() / 86400.0


def check_tls(host: str, port: int = 443, warn_days: int = 14, timeout: float = 5.0) -> dict:
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as s:
                cert = s.getpeercert()
        days = days_until_expiry(cert["notAfter"])
        return {"name": "tls", "ok": days > warn_days,
                "detail": f"certificate expires in {days:.0f} days (warn under {warn_days})", "ms": None}
    except (OSError, ssl.SSLError) as e:
        return {"name": "tls", "ok": False, "detail": str(e), "ms": None}


def check_http(url: str, timeout: float = 5.0, max_ms: float = 500.0) -> dict:
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            status = r.status
        ms = (time.perf_counter() - t0) * 1000
        ok = 200 <= status < 400 and ms <= max_ms
        return {"name": "http", "ok": ok, "detail": f"status {status}, {ms:.1f} ms (limit {max_ms:.0f} ms)",
                "ms": round(ms, 2)}
    except urllib.error.HTTPError as e:
        return {"name": "http", "ok": False, "detail": f"status {e.code}", "ms": None}
    except (urllib.error.URLError, OSError) as e:
        return {"name": "http", "ok": False, "detail": str(e), "ms": None}
