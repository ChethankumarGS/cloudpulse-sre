"""Scan JSON-lines application logs and raise alerts on error volume and slow requests."""
import json
from collections import Counter


def scan(lines, error_threshold: int = 5, slow_ms: float = 1000.0, slow_threshold: int = 3) -> dict:
    levels = Counter()
    errors = Counter()
    slow = 0
    bad = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            bad += 1
            continue
        level = str(rec.get("level", "info")).lower()
        levels[level] += 1
        if level == "error":
            errors[str(rec.get("msg", rec.get("message", "unknown")))] += 1
        if float(rec.get("duration_ms", 0) or 0) >= slow_ms:
            slow += 1
    alerts = []
    total_errors = levels["error"]
    if total_errors > error_threshold:
        top = errors.most_common(1)[0]
        alerts.append(f"{total_errors} errors (threshold {error_threshold}); most common: '{top[0]}' x{top[1]}")
    if slow > slow_threshold:
        alerts.append(f"{slow} requests at or over {slow_ms:.0f} ms (threshold {slow_threshold})")
    return {"levels": dict(levels), "unparsable": bad, "slow_requests": slow,
            "top_errors": errors.most_common(3), "alerts": alerts, "ok": not alerts}
